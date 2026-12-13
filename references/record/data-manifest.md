# 原始数据清单

Manifest 记录原始文件、处理副本、分析脚本和产物的追溯关系；备份按机构备份流程执行，大文件保留在 Git 仓库之外。

## 字段

| 字段 | 说明 |
|---|---|
| `record_id` | 对应记录编号 `LAB-YYYYMMDD-NN` |
| `sample_id` | 样本编号、孔位或动物编号 |
| `role` | `raw` / `processed` / `derived` / `script` / `figure` |
| `file_path` | 本地相对路径、机构存储路径或外部链接 |
| `file_type` | FCS、TIF、CSV、AB1、XLSX、CZI、LIF、ND2、RAW 等 |
| `size_bytes` | 本地文件大小；远程链接可留空 |
| `sha256` | 本地文件哈希；远程链接可留空 |
| `processed_from` | 处理副本由哪个原始文件生成 |
| `software_version` | 采集或分析软件及版本 |
| `notes` | 裁剪、压缩、导出或异常说明 |

## 命令

```bash
# 从记录提取文件路径，生成清单；已存在时默认不覆盖，确需重建加 --force
python scripts/manifest.py init --record <记录.md> --out data-manifest.json

# 校验本地文件存在、大小和哈希
python scripts/manifest.py verify --manifest data-manifest.json

# 导出 CSV 交接表
python scripts/manifest.py export --manifest data-manifest.json --out data-manifest.csv

# 把已有清单回填到记录头；--dry-run 只预演，不写文件
python scripts/manifest.py link --record <记录.md> --manifest data-manifest.json --dry-run

# 安全刷新已有清单；保留人工字段，冲突项阻断，定稿记录需先 amend
python scripts/manifest.py refresh --record <记录.md> [--out data-manifest.json] --dry-run
```

## 规则

- 原始文件设为只读；处理副本单独命名 `_processed`，不在原图或原始 FCS/AB1 上覆盖。
- 记录头可写 `manifest: data-manifest.json`，便于检索和交接。
- 外部链接或机构存储无法本地计算哈希时，保留路径和访问说明；不要编造哈希。
- 清单条目必须能追溯到样本编号和记录编号。
