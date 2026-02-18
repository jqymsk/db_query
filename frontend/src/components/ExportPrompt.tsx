/** AI export prompt component for query results. */

import React from "react";
import { Alert, Button, Space } from "antd";
import { DownloadOutlined, CloseOutlined } from "@ant-design/icons";

interface ExportPromptProps {
  visible: boolean;
  rowCount: number;
  onExport: (format: "csv" | "json") => void;
  onDismiss: () => void;
  recommendedFormat?: "csv" | "json";
}

export const ExportPrompt: React.FC<ExportPromptProps> = ({
  visible,
  rowCount,
  onExport,
  onDismiss,
  recommendedFormat,
}) => {
  if (!visible) {
    return null;
  }

  const isLargeDataset = rowCount > 10000;

  const message = isLargeDataset
    ? "数据量较大，建议导出后在本地处理。需要导出吗？"
    : "需要将这次查询结果导出为 CSV 或 JSON 文件吗？";

  const alertType = isLargeDataset ? "warning" : "info";
  const icon = isLargeDataset ? "⚠️" : "💡";

  return (
    <Alert
      message={
        <Space size="middle" style={{ width: "100%", justifyContent: "space-between" }}>
          <span>
            {icon} {message}
          </span>
          <Space size="small">
            <Button
              type={recommendedFormat === "csv" ? "primary" : "default"}
              icon={<DownloadOutlined />}
              onClick={() => onExport("csv")}
              size="small"
            >
              导出 CSV
            </Button>
            <Button
              type={recommendedFormat === "json" ? "primary" : "default"}
              icon={<DownloadOutlined />}
              onClick={() => onExport("json")}
              size="small"
            >
              导出 JSON
            </Button>
            <Button
              type="text"
              icon={<CloseOutlined />}
              onClick={onDismiss}
              size="small"
            >
              不需要
            </Button>
          </Space>
        </Space>
      }
      type={alertType}
      style={{
        borderWidth: 2,
        borderRadius: 2,
      }}
      showIcon={false}
    />
  );
};
