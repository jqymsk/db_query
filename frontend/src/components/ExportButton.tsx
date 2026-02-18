/** Export button with dropdown menu for query execution and export. */

import React from "react";
import { Dropdown, Button } from "antd";
import type { MenuProps } from "antd";
import {
  DownOutlined,
  PlayCircleOutlined,
  FileExcelOutlined,
  FileTextOutlined,
} from "@ant-design/icons";

interface ExportButtonProps {
  onExecute: () => void;
  onExecuteAndExport: (format: "csv" | "json") => void;
  loading?: boolean;
  disabled?: boolean;
}

export const ExportButton: React.FC<ExportButtonProps> = ({
  onExecute,
  onExecuteAndExport,
  loading = false,
  disabled = false,
}) => {
  const menuItems: MenuProps["items"] = [
    {
      key: "execute",
      label: "执行查询",
      icon: <PlayCircleOutlined />,
      onClick: onExecute,
    },
    {
      type: "divider",
    },
    {
      key: "export-csv",
      label: "执行并导出 CSV",
      icon: <FileExcelOutlined />,
      onClick: () => onExecuteAndExport("csv"),
    },
    {
      key: "export-json",
      label: "执行并导出 JSON",
      icon: <FileTextOutlined />,
      onClick: () => onExecuteAndExport("json"),
    },
  ];

  return (
    <Dropdown
      menu={{ items: menuItems }}
      trigger={["click"]}
      disabled={disabled || loading}
    >
      <Button type="primary" loading={loading} disabled={disabled}>
        执行 <DownOutlined />
      </Button>
    </Dropdown>
  );
};
