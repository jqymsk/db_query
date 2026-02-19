/** Query result table component with pagination. */

import React, { useState, useMemo } from "react";
import { Table, Tag } from "antd";
import { QueryResult } from "../types/query";

interface ResultTableProps {
  result: QueryResult | null;
  loading?: boolean;
}

function formatCellValue(value: unknown): React.ReactNode {
  if (value === null || value === undefined) {
    return <Tag color="default">NULL</Tag>;
  }
  if (typeof value === "boolean") {
    return value ? "✓" : "✗";
  }
  if (value instanceof Date) {
    return value.toLocaleString();
  }
  return String(value);
}

export const ResultTable: React.FC<ResultTableProps> = ({
  result,
  loading = false,
}) => {
  const [pagination, setPagination] = useState({
    current: 1,
    pageSize: 50,
  });

  const columns = useMemo(() => {
    if (!result) return [];
    return result.columns.map((col) => ({
      title: col.name,
      dataIndex: col.name,
      key: col.name,
      render: formatCellValue,
    }));
  }, [result]);

  const dataSource = useMemo(() => {
    if (!result) return [];
    return result.rows.map((row, index) => ({ ...row, key: index }));
  }, [result]);

  if (!result) {
    return null;
  }

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <Tag color="blue">Rows: {result.rowCount}</Tag>
        <Tag color="green">Execution Time: {result.executionTimeMs}ms</Tag>
      </div>
      <Table
        columns={columns}
        dataSource={dataSource}
        loading={loading}
        pagination={{
          current: pagination.current,
          pageSize: pagination.pageSize,
          total: result.rowCount,
          showSizeChanger: true,
          showTotal: (total) => `Total ${total} rows`,
          pageSizeOptions: ["10", "50", "100", "500"],
        }}
        onChange={(newPagination) => {
          setPagination({
            current: newPagination.current ?? 1,
            pageSize: newPagination.pageSize ?? 50,
          });
        }}
        scroll={{ x: "max-content" }}
      />
    </div>
  );
};
