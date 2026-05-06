# GitHub 推送 & 自动打包指引

## 第一步：在 GitHub 创建仓库

1. 打开 https://github.com/new
2. 填写仓库名称，如 `desensitize-tool`
3. 选择 **Private**（私有，保护源码）或 Public
4. **不要**勾选"Initialize this repository"（因为本地已有代码）
5. 点击「Create repository」

---

## 第二步：将本地代码推送到 GitHub

在终端（macOS/Linux）或 Git Bash（Windows）中执行：

```bash
# 进入项目目录
cd desensitize-tool

# 关联远程仓库（替换为你的 GitHub 用户名和仓库名）
git remote add origin https://github.com/YOUR_USERNAME/desensitize-tool.git

# 推送代码
git branch -M main
git push -u origin main
```

---

## 第三步：触发自动打包

### 方式 A：推送版本 Tag（推荐，正式发版用）

```bash
# 打 tag 并推送（自动触发三平台打包 + 创建 Release）
git tag v1.0.0
git push origin v1.0.0
```

推送 tag 后，GitHub Actions 会自动：
1. 在 Windows Runner 上打包 `.exe`
2. 在 macOS Runner 上打包 macOS 二进制
3. 在 Ubuntu Runner 上打包 Linux 二进制
4. 创建 GitHub Release，附上三个可执行文件

**整个过程约 10-15 分钟。**

### 方式 B：手动触发（测试用）

1. 打开仓库页面 → Actions 标签
2. 左侧选择「Build & Release」
3. 点击「Run workflow」
4. 输入版本号（如 `v1.0.0-beta`）
5. 点击「Run workflow」确认

---

## 第四步：查看构建结果

1. 打开仓库页面 → Actions 标签，查看构建进度
2. 构建成功后，打开 Releases 页面查看发布的文件
3. 将 Release 页面链接分享给用户下载

---

## 常见问题

### Q: 构建失败怎么办？
点击失败的 Job 查看详细日志，常见原因：
- 依赖安装失败：检查 `pyproject.toml` 中的依赖版本
- 隐藏模块缺失：在 `build-release.yml` 中添加 `--hidden-import xxx`
- tkinter 未安装（Linux）：已在 workflow 中添加 `python3-tk`

### Q: 如何更新版本？
```bash
# 修改代码后
git add -A
git commit -m "feat: 新功能描述"
git tag v1.1.0
git push origin main
git push origin v1.1.0
```

### Q: macOS 用户提示"无法打开，因为无法验证开发者"？
这是 Apple Gatekeeper 的安全机制，解决方法：
1. 右键点击文件 → 打开 → 再次点击「打开」
2. 或在终端运行：`xattr -d com.apple.quarantine desensitize-lite-macos`

### Q: 如何添加应用图标？
1. 准备图标文件：
   - Windows：`.ico` 格式（256x256）
   - macOS：`.icns` 格式
2. 放入项目根目录
3. 在 `build-release.yml` 中添加 `--icon icon.ico`（Windows）或 `--icon icon.icns`（macOS）

---

## 目录结构说明

```
desensitize-tool/
├── .github/
│   └── workflows/
│       └── build-release.yml    ← GitHub Actions 工作流（核心）
├── core/
│   ├── __init__.py
│   ├── engine.py                ← 脱敏引擎（正则 + 替换逻辑）
│   └── file_processor.py        ← 文件处理（Excel/PDF/ZIP等）
├── gui/
│   └── app.py                   ← tkinter GUI 界面
├── tests/
│   └── test_engine.py           ← 单元测试（9个，全部通过）
├── main.py                      ← 程序入口（GUI + CLI 双模式）
├── pyproject.toml               ← Python 项目配置
├── desensitize.spec             ← PyInstaller 打包配置
├── build_windows.bat            ← Windows 本地打包脚本
├── build_mac.sh                 ← macOS 本地打包脚本
├── README.md                    ← 用户使用说明
└── GITHUB_SETUP.md              ← 本文件
```
