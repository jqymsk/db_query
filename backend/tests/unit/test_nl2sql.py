"""Unit tests for natural language to SQL conversion service."""

import pytest
import json
from unittest.mock import AsyncMock, patch, MagicMock
from app.services.nl2sql import (
    NaturalLanguageToSQLService,
    EXPORT_TRIGGERS,
    CSV_FORMAT_WORDS,
    JSON_FORMAT_WORDS,
)
from app.models.schemas import ExportIntent


@pytest.fixture
def nl2sql_service():
    """Create NaturalLanguageToSQLService instance."""
    return NaturalLanguageToSQLService()


@pytest.fixture
def sample_metadata():
    """Sample database metadata."""
    return {
        "tables": [
            {
                "name": "users",
                "schemaName": "public",
                "rowCount": 100,
                "columns": [
                    {
                        "name": "id",
                        "dataType": "integer",
                        "nullable": False,
                        "primaryKey": True,
                        "unique": False,
                        "defaultValue": None,
                    },
                    {
                        "name": "name",
                        "dataType": "character varying",
                        "nullable": False,
                        "primaryKey": False,
                        "unique": False,
                        "defaultValue": None,
                    },
                    {
                        "name": "email",
                        "dataType": "character varying",
                        "nullable": False,
                        "primaryKey": False,
                        "unique": True,
                        "defaultValue": None,
                    },
                ],
            },
            {
                "name": "orders",
                "schemaName": "public",
                "rowCount": 500,
                "columns": [
                    {
                        "name": "id",
                        "dataType": "integer",
                        "nullable": False,
                        "primaryKey": True,
                        "unique": False,
                        "defaultValue": None,
                    },
                    {
                        "name": "user_id",
                        "dataType": "integer",
                        "nullable": False,
                        "primaryKey": False,
                        "unique": False,
                        "defaultValue": None,
                    },
                    {
                        "name": "total",
                        "dataType": "numeric",
                        "nullable": False,
                        "primaryKey": False,
                        "unique": False,
                        "defaultValue": None,
                    },
                ],
            },
        ],
        "views": [
            {
                "name": "user_summary",
                "schemaName": "public",
                "columns": [
                    {"name": "total_users", "dataType": "bigint"},
                ],
            }
        ],
    }


class TestExportIntentDetection:
    """Test export intent detection from natural language."""

    def test_detect_export_intent_no_export(self, nl2sql_service):
        """Test detection when no export intent is present."""
        result = nl2sql_service._detect_export_intent("Show me all users")
        assert result.should_export is False
        assert result.format is None

    def test_detect_export_intent_export_keyword(self, nl2sql_service):
        """Test detection with export keyword."""
        result = nl2sql_service._detect_export_intent("查询所有用户并导出")
        assert result.should_export is True

    def test_detect_export_intent_download_keyword(self, nl2sql_service):
        """Test detection with download keyword."""
        result = nl2sql_service._detect_export_intent("Download all users")
        assert result.should_export is True

    def test_detect_export_intent_save_keyword(self, nl2sql_service):
        """Test detection with save keyword."""
        result = nl2sql_service._detect_export_intent("Save the query results")
        assert result.should_export is True

    def test_detect_export_intent_csv_format(self, nl2sql_service):
        """Test detection with CSV format."""
        result = nl2sql_service._detect_export_intent("查询所有用户并导出为 CSV")
        assert result.should_export is True
        assert result.format == "csv"

    def test_detect_export_intent_json_format(self, nl2sql_service):
        """Test detection with JSON format."""
        result = nl2sql_service._detect_export_intent("Export all users as JSON")
        assert result.should_export is True
        assert result.format == "json"

    def test_detect_export_intent_spreadsheet_format(self, nl2sql_service):
        """Test detection with spreadsheet keyword (maps to CSV)."""
        result = nl2sql_service._detect_export_intent("Export to spreadsheet")
        assert result.should_export is True
        assert result.format == "csv"

    def test_detect_export_intent_chinese_export(self, nl2sql_service):
        """Test detection with Chinese export keywords."""
        result = nl2sql_service._detect_export_intent("输出所有订单数据")
        assert result.should_export is True

    def test_detect_export_intent_case_insensitive(self, nl2sql_service):
        """Test that detection is case insensitive."""
        result = nl2sql_service._detect_export_intent("EXPORT all users to CSV")
        assert result.should_export is True
        assert result.format == "csv"


class TestGenerateSql:
    """Test SQL generation from natural language."""

    @pytest.mark.asyncio
    async def test_generate_sql_basic_query(self, nl2sql_service, sample_metadata):
        """Test generating SQL from basic natural language query."""
        # Mock Gemini response with JSON format
        mock_response = MagicMock()
        mock_response.text = json.dumps({
            "sql": "SELECT * FROM public.users LIMIT 100",
            "should_export": False,
            "export_format": None
        })

        with patch.object(
            nl2sql_service.client.aio.models,
            "generate_content",
            new=AsyncMock(return_value=mock_response),
        ) as mock_create:
            result = await nl2sql_service.generate_sql(
                user_prompt="Show me all users",
                metadata=sample_metadata,
            )

            # Verify Gemini was called
            mock_create.assert_called_once()

            # Verify result structure
            assert "sql" in result
            assert "explanation" in result
            assert "export_intent" in result
            assert result["sql"] == "SELECT * FROM public.users LIMIT 100"
            assert "Show me all users" in result["explanation"]
            assert result["export_intent"].should_export is False

    @pytest.mark.asyncio
    async def test_generate_sql_with_export_intent(self, nl2sql_service, sample_metadata):
        """Test generating SQL with export intent."""
        # Mock Gemini response with export intent
        mock_response = MagicMock()
        mock_response.text = json.dumps({
            "sql": "SELECT * FROM public.users LIMIT 1000",
            "should_export": True,
            "export_format": "csv"
        })

        with patch.object(
            nl2sql_service.client.aio.models,
            "generate_content",
            new=AsyncMock(return_value=mock_response),
        ):
            result = await nl2sql_service.generate_sql(
                user_prompt="查询所有用户并导出为 CSV",
                metadata=sample_metadata,
            )

            assert result["sql"] == "SELECT * FROM public.users LIMIT 1000"
            assert result["export_intent"].should_export is True
            assert result["export_intent"].format == "csv"

    @pytest.mark.asyncio
    async def test_generate_sql_removes_json_markdown(self, nl2sql_service, sample_metadata):
        """Test that generated SQL removes JSON markdown code blocks."""
        # Mock Gemini response with markdown
        mock_response = MagicMock()
        mock_response.text = '```json\n{"sql": "SELECT * FROM public.users LIMIT 100", "should_export": false, "export_format": null}\n```'

        with patch.object(
            nl2sql_service.client.aio.models,
            "generate_content",
            new=AsyncMock(return_value=mock_response),
        ):
            result = await nl2sql_service.generate_sql(
                user_prompt="Show me all users",
                metadata=sample_metadata,
            )

            # Should have removed markdown and parsed JSON
            assert result["sql"] == "SELECT * FROM public.users LIMIT 100"

    @pytest.mark.asyncio
    async def test_generate_sql_fallback_plain_sql(self, nl2sql_service, sample_metadata):
        """Test fallback when response is plain SQL (not JSON)."""
        # Mock Gemini response with plain SQL
        mock_response = MagicMock()
        mock_response.text = "SELECT * FROM public.users LIMIT 100"

        with patch.object(
            nl2sql_service.client.aio.models,
            "generate_content",
            new=AsyncMock(return_value=mock_response),
        ):
            result = await nl2sql_service.generate_sql(
                user_prompt="Show me all users",
                metadata=sample_metadata,
            )

            # Should use plain SQL and keyword-based export detection
            assert result["sql"] == "SELECT * FROM public.users LIMIT 100"
            assert result["export_intent"].should_export is False

    @pytest.mark.asyncio
    async def test_generate_sql_keyword_export_detection_fallback(self, nl2sql_service, sample_metadata):
        """Test keyword-based export detection when AI doesn't detect it."""
        # Mock Gemini response without export detection
        mock_response = MagicMock()
        mock_response.text = json.dumps({
            "sql": "SELECT * FROM public.users LIMIT 1000",
            "should_export": False,
            "export_format": None
        })

        with patch.object(
            nl2sql_service.client.aio.models,
            "generate_content",
            new=AsyncMock(return_value=mock_response),
        ):
            result = await nl2sql_service.generate_sql(
                user_prompt="导出所有用户为 CSV",
                metadata=sample_metadata,
            )

            # Keyword detection should override AI detection
            assert result["export_intent"].should_export is True
            assert result["export_intent"].format == "csv"

    @pytest.mark.asyncio
    async def test_generate_sql_with_chinese_prompt(self, nl2sql_service, sample_metadata):
        """Test generating SQL from Chinese natural language."""
        # Mock Gemini response
        mock_response = MagicMock()
        mock_response.text = json.dumps({
            "sql": "SELECT * FROM public.users LIMIT 100",
            "should_export": False,
            "export_format": None
        })

        with patch.object(
            nl2sql_service.client.aio.models,
            "generate_content",
            new=AsyncMock(return_value=mock_response),
        ):
            result = await nl2sql_service.generate_sql(
                user_prompt="显示所有用户",
                metadata=sample_metadata,
            )

            assert "sql" in result
            assert result["sql"] == "SELECT * FROM public.users LIMIT 100"

    @pytest.mark.asyncio
    async def test_generate_sql_handles_api_error(self, nl2sql_service, sample_metadata):
        """Test that API errors are properly raised."""
        # Mock Gemini to raise error
        with patch.object(
            nl2sql_service.client.aio.models,
            "generate_content",
            new=AsyncMock(side_effect=Exception("Gemini API error")),
        ):
            with pytest.raises(Exception) as exc_info:
                await nl2sql_service.generate_sql(
                    user_prompt="Show me all users",
                    metadata=sample_metadata,
                )

            assert "Failed to generate SQL" in str(exc_info.value)
            assert "Gemini API error" in str(exc_info.value)


class TestBuildPrompt:
    """Test prompt building for Gemini."""

    def test_build_prompt_includes_schema(self, nl2sql_service, sample_metadata):
        """Test that prompt includes database schema information."""
        prompt = nl2sql_service._build_prompt(
            user_prompt="Show me all users",
            metadata=sample_metadata,
        )

        # Check prompt contains schema
        assert "users" in prompt
        assert "orders" in prompt
        assert "public" in prompt
        assert "100 rows" in prompt
        assert "500 rows" in prompt

        # Check column information
        assert "id" in prompt
        assert "name" in prompt
        assert "email" in prompt
        assert "PRIMARY KEY" in prompt
        assert "UNIQUE" in prompt

        # Check user query is included
        assert "Show me all users" in prompt

    def test_build_prompt_includes_export_instructions(self, nl2sql_service, sample_metadata):
        """Test that prompt includes export intent detection instructions."""
        prompt = nl2sql_service._build_prompt(
            user_prompt="Export all users",
            metadata=sample_metadata,
        )

        # Check export detection instructions
        assert "Export Intent Detection" in prompt
        assert "should_export" in prompt
        assert "export_format" in prompt

        # Check trigger words are included
        for trigger in EXPORT_TRIGGERS[:3]:  # Check first few triggers
            assert trigger in prompt

    def test_build_prompt_includes_views(self, nl2sql_service, sample_metadata):
        """Test that prompt includes view information."""
        prompt = nl2sql_service._build_prompt(
            user_prompt="Query views",
            metadata=sample_metadata,
        )

        assert "View:" in prompt
        assert "user_summary" in prompt
        assert "total_users" in prompt

    def test_build_prompt_includes_rules(self, nl2sql_service, sample_metadata):
        """Test that prompt includes generation rules."""
        prompt = nl2sql_service._build_prompt(
            user_prompt="Test query",
            metadata=sample_metadata,
        )

        assert "Rules:" in prompt
        assert "SELECT" in prompt
        assert "LIMIT" in prompt
        assert "PostgreSQL" in prompt
        assert "English and Chinese" in prompt

    def test_build_prompt_json_output_format(self, nl2sql_service, sample_metadata):
        """Test that prompt specifies JSON output format."""
        prompt = nl2sql_service._build_prompt(
            user_prompt="Test query",
            metadata=sample_metadata,
        )

        assert "Output format (JSON)" in prompt
        assert '"sql"' in prompt
        assert '"should_export"' in prompt
        assert '"export_format"' in prompt

    def test_build_prompt_empty_metadata(self, nl2sql_service):
        """Test prompt building with empty metadata."""
        metadata = {"tables": [], "views": []}

        prompt = nl2sql_service._build_prompt(
            user_prompt="Test query",
            metadata=metadata,
        )

        assert "Database Schema:" in prompt
        assert "Test query" in prompt
