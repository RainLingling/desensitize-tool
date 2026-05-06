# 数据脱敏工具 · Desensitize Tool

**金融文件一键脱敏 · 本地离线 · 零数据上传**

> 专为金融机构设计，上传前对企业材料进行本地脱敏处理，保护客户隐私。

---

## 功能特性

### Lite 版（免费）
- ✅ Excel / CSV / TXT 文件脱敏
- ✅ ZIP 压缩包批量处理（自动解包→脱敏→重新打包）
- ✅ 文字型 PDF 脱敏
- ✅ 7 类敏感字段自动识别：
  - 公司名称（保留行业特征，如"某科技公司"）
  - 法定代表人姓名
  - 身份证号（18位）
  - 手机号（中国大陆）
  - 邮箱地址
  - 统一社会信用代码
  - 银行卡号

### Pro 版（付费）
- ✅ Lite 版全部功能
- ✅ 扫描件 PDF（OCR 识别后脱敏）
- ✅ Word 文档（.docx）
- ✅ 图片文件（.jpg/.png）
- ✅ 智能语义识别（上下文感知）

---

## 快速开始

### 方式一：下载可执行文件（推荐）

前往 [Releases](../../releases) 页面下载对应平台的可执行文件：

| 平台 | 文件名 | 说明 |
|------|--------|------|
| Windows | `desensitize-lite-windows.exe` | 双击运行，无需安装 |
| macOS | `desensitize-lite-macos` | 终端运行或双击 |
| Linux | `desensitize-lite-linux` | 终端运行 |

### 方式二：从源码运行

```bash
# 安装依赖
pip install openpyxl pdfplumber

# 启动 GUI
python main.py

# 命令行模式
python main.py --cli --input ./files --output ./clean
```

---

## 使用说明

### GUI 模式
1. 启动程序，将文件或文件夹拖入窗口
2. 点击「一键脱敏」
3. 处理完成后，脱敏文件保存在原目录的 `_desensitized` 子文件夹中

### 命令行模式
```bash
# 处理单个文件
desensitize --input company_data.xlsx --output clean/

# 批量处理目录
desensitize --input ./documents/ --output ./clean/

# 处理 ZIP 压缩包
desensitize --input materials.zip --output ./clean/

# 查看帮助
desensitize --help
```

---

## 脱敏规则说明

| 字段类型 | 识别方式 | 替换结果示例 |
|----------|----------|-------------|
| 公司名称 | 正则 + 行业关键词 | 北京某科技有限公司 → 某科技公司 |
| 法人姓名 | 上下文 + 中文姓名正则 | 张三 → 张某某 |
| 身份证号 | 18位标准格式 | 110101199001011234 → 1101**********1234 |
| 手机号 | 1[3-9]xxxxxxxxx | 13812345678 → 138****5678 |
| 邮箱 | 标准邮箱格式 | user@company.com → u***@***.com |
| 统一社会信用代码 | 18位标准格式 | 91110000XXXXXXXX → 某信用代码 |
| 银行卡号 | 16-19位数字串 | 6222021234567890 → 6222****7890 |

---

## 构建说明

本项目使用 GitHub Actions 自动构建三平台可执行文件。

```bash
# 手动触发构建（需要 GitHub 仓库权限）
# 推送 tag 即可自动触发：
git tag v1.0.0
git push origin v1.0.0
```

---

## 许可证

MIT License · 仅供学习和内部使用
