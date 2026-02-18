"""Natural Language to SQL conversion service using Google Gemini."""

from google import genai
from google.genai import types
from app.config import settings
from app.models.database import DatabaseType
from app.models.schemas import ExportIntent
import logging

logger = logging.getLogger(__name__)

# Export intent trigger words
EXPORT_TRIGGERS = ["导出", "export", "下载", "download", "保存", "save", "输出", "output"]
CSV_FORMAT_WORDS = ["csv", "表格", "spreadsheet", "excel", "xlsx", "xls"]
JSON_FORMAT_WORDS = ["json"]


class NaturalLanguageToSQLService:
    """Service for converting natural language queries to SQL using Google Gemini."""

    def __init__(self):
        """Initialize Gemini client."""
        self.client = genai.Client(api_key=settings.gemini_api_key)
        self.model_id = "gemini-3-flash-preview"  # Using Gemini 3.0 Flash Preview

    def _build_prompt(
        self, user_prompt: str, metadata: dict, db_type: DatabaseType = DatabaseType.POSTGRESQL
    ) -> str:
        """Build the prompt for Gemini with database metadata context.

        Args:
            user_prompt: Natural language query from user
            metadata: Database schema metadata dictionary
            db_type: Database type (PostgreSQL or MySQL)

        Returns:
            Complete prompt string for Gemini
        """
        # Build schema context
        schema_context = []
        for table in metadata.get("tables", []):
            columns_info = []
            for col in table.get("columns", []):
                col_desc = f"  - {col['name']} ({col['dataType']})"
                if col.get("primaryKey"):
                    col_desc += " PRIMARY KEY"
                if not col.get("nullable", True):
                    col_desc += " NOT NULL"
                if col.get("unique"):
                    col_desc += " UNIQUE"
                columns_info.append(col_desc)

            row_count = table.get("rowCount", "unknown")
            table_info = f"Table: {table['schemaName']}.{table['name']} ({row_count} rows)\n"
            table_info += "\n".join(columns_info)
            schema_context.append(table_info)

        for view in metadata.get("views", []):
            columns_info = [f"  - {col['name']} ({col['dataType']})" for col in view.get("columns", [])]
            view_info = f"View: {view['schemaName']}.{view['name']}\n"
            view_info += "\n".join(columns_info)
            schema_context.append(view_info)

        schema_text = "\n\n".join(schema_context)

        # Build database-specific rules
        if db_type == DatabaseType.MYSQL:
            db_name = "MySQL"
            syntax_rules = """3. Use backticks for identifiers (e.g., `table_name`, `column_name`)
4. Return valid MySQL syntax
5. Use MySQL LIMIT syntax (LIMIT n)
6. Be aware of MySQL-specific features like AUTO_INCREMENT"""
        else:
            db_name = "PostgreSQL"
            syntax_rules = """3. Use proper schema qualification (schema.table)
4. Return valid PostgreSQL syntax
5. Use double quotes for identifiers if needed"""

        system_message = f"""You are an expert SQL query generator for {db_name} databases.

Database Schema:
{schema_text}

Rules:
1. Generate ONLY SELECT queries (no INSERT/UPDATE/DELETE/DROP)
2. Always include LIMIT clause (max 1000 rows)
{syntax_rules}
7. Handle both English and Chinese natural language
8. Be concise - return just the SQL query

Export Intent Detection:
- Detect if user wants to export/download/save the query results
- Export trigger words: {', '.join(EXPORT_TRIGGERS)}
- CSV format indicators: {', '.join(CSV_FORMAT_WORDS)}
- JSON format indicators: {', '.join(JSON_FORMAT_WORDS)}

Output format (JSON):
{{
  "sql": "YOUR_SQL_QUERY_HERE",
  "should_export": true/false,
  "export_format": "csv" or "json" or null
}}

Return ONLY valid JSON, no explanations, no markdown."""

        return f"{system_message}\n\nUser Query: {user_prompt}"

    def _detect_export_intent(self, user_prompt: str) -> ExportIntent:
        """Detect export intent from user prompt using keyword matching.

        Args:
            user_prompt: Natural language query from user

        Returns:
            ExportIntent with should_export and format
        """
        prompt_lower = user_prompt.lower()

        # Check for export triggers
        should_export = any(trigger in prompt_lower for trigger in EXPORT_TRIGGERS)

        if not should_export:
            return ExportIntent(should_export=False, format=None)

        # Detect format
        export_format = None
        if any(word in prompt_lower for word in CSV_FORMAT_WORDS):
            export_format = "csv"
        elif any(word in prompt_lower for word in JSON_FORMAT_WORDS):
            export_format = "json"

        return ExportIntent(should_export=True, format=export_format)

    async def generate_sql(
        self, user_prompt: str, metadata: dict, db_type: DatabaseType = DatabaseType.POSTGRESQL
    ) -> dict:
        """Convert natural language to SQL query with export intent detection.

        Args:
            user_prompt: Natural language query
            metadata: Database schema metadata dictionary
            db_type: Database type (PostgreSQL or MySQL)

        Returns:
            Dict with 'sql', 'explanation', and 'export_intent' keys

        Raises:
            Exception: If Gemini API call fails
        """
        try:
            prompt = self._build_prompt(user_prompt, metadata, db_type)

            # Call Gemini API
            response = await self.client.aio.models.generate_content(
                model=self.model_id,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.1,  # Low temperature for consistent SQL generation
                    max_output_tokens=1000,  # Increased to avoid truncation
                ),
            )

            response_text = response.text.strip()

            # Clean up the response (remove markdown code blocks if present)
            if response_text.startswith("```json"):
                response_text = response_text.replace("```json", "").replace("```", "").strip()
            elif response_text.startswith("```"):
                response_text = response_text.replace("```", "").strip()

            # Try to parse JSON response
            generated_sql = ""
            export_intent = self._detect_export_intent(user_prompt)

            try:
                import json
                parsed = json.loads(response_text)

                # Handle nested JSON case: if sql field contains JSON string
                sql_value = parsed.get("sql", "")
                if isinstance(sql_value, str) and sql_value.strip().startswith("{"):
                    try:
                        nested = json.loads(sql_value)
                        generated_sql = nested.get("sql", sql_value).strip()
                    except json.JSONDecodeError:
                        generated_sql = sql_value.strip()
                else:
                    generated_sql = sql_value.strip() if isinstance(sql_value, str) else ""

                # Use AI-detected export intent if available, otherwise use keyword detection
                if "should_export" in parsed:
                    ai_should_export = parsed.get("should_export", False)
                    ai_format = parsed.get("export_format")
                    # Map excel to csv
                    if ai_format and ai_format.lower() in ["excel", "xlsx", "xls"]:
                        ai_format = "csv"
                    # Merge AI detection with keyword detection (prefer AI if it detected export)
                    if ai_should_export or export_intent.should_export:
                        export_intent = ExportIntent(
                            should_export=True,
                            format=ai_format or export_intent.format
                        )
            except json.JSONDecodeError:
                # Fallback: treat response as plain SQL
                generated_sql = response_text
                if generated_sql.startswith("```sql"):
                    generated_sql = generated_sql.replace("```sql", "").replace("```", "").strip()

            # Generate explanation
            explanation = f"Generated SQL from: {user_prompt}"

            logger.info(f"Generated SQL for prompt: {user_prompt[:50]}...")

            return {
                "sql": generated_sql,
                "explanation": explanation,
                "export_intent": export_intent,
            }

        except Exception as e:
            logger.error(f"Failed to generate SQL: {str(e)}")
            raise Exception(f"Failed to generate SQL: {str(e)}")


# Global instance
nl2sql_service = NaturalLanguageToSQLService()
