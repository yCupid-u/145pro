# 145pro

本项目包含 Java 后端、Vue3 前端管理端和 Python 算法端代码，主要用于电力/信号相关业务的数据管理、识别分析、信号处理和算法实验。

## 项目结构

```text
145pro/
├── ruoyi-vue-pro/ruoyi-vue-pro/             # Java 后端，基于 RuoYi-Vue-Pro / Spring Boot
├── yudao-ui-admin-vue3/yudao-ui-admin-vue3/ # Vue3 + Vite 前端管理端
└── python/                                  # 算法端与信号处理、识别、采集、接口脚本
```

## 后端

后端代码位于 `ruoyi-vue-pro/ruoyi-vue-pro/`，采用 Java 17、Spring Boot 3.4.1 和 Maven 多模块结构。主要模块包括：

- `yudao-server`：服务启动入口
- `yudao-module-system`：系统管理模块
- `yudao-module-infra`：基础设施模块
- `yudao-module-electric`：电力业务模块
- `yudao-framework`、`yudao-dependencies`：公共框架与依赖管理

启动前请准备数据库、Redis 等基础服务，并根据本地环境调整配置文件。

```bash
cd ruoyi-vue-pro/ruoyi-vue-pro
mvn clean install -DskipTests
mvn -pl yudao-server -am spring-boot:run
```

## 前端

前端代码位于 `yudao-ui-admin-vue3/yudao-ui-admin-vue3/`，采用 Vue3、Vite、TypeScript、Element Plus 和 pnpm。

```bash
cd yudao-ui-admin-vue3/yudao-ui-admin-vue3
pnpm install
pnpm dev
```

常用命令：

```bash
pnpm ts:check
pnpm lint:eslint
pnpm build:prod
```

## 算法端

算法与信号处理代码位于 `python/`，包含 IQ 数据处理、频谱绘制、模型调用、网络识别、降噪服务、仪器采集和 Java/Python 联调脚本。

主要入口和脚本：

- `web28.py`、`web28_cpu.py`：算法 Web 服务入口
- `denoise.py`、`call_denoising_api.py`：降噪处理与接口调用
- `Recognize_Network.py`、`Recognize_bfx.py`、`Recognize_vga.py`：识别相关脚本
- `RigolConnect.py`、`rigolConnect2.py`：仪器连接与采集
- `java_python_demo.py`：Java 调用 Python 示例

建议使用虚拟环境运行算法代码：

```bash
cd python
python -m venv .venv
.\.venv\Scripts\activate
```

如果当前没有统一的 `requirements.txt`，请根据实际运行脚本补充依赖，例如 Flask、NumPy、Pandas、PyTorch、Matplotlib、SciPy、PySerial、Neo4j 驱动等。

## 数据文件与上传策略

仓库仅发布代码、配置模板和必要说明文档，不上传本地数据、模型权重、训练检查点、采集结果、数据库、缓存和构建产物。

已通过根目录 `.gitignore` 排除的典型内容包括：

- IQ 原始数据与采集切片：`python/iq_data/`
- 采集输出：`python/outputs/`
- 模型权重和训练检查点：`*.pth`、`*.pt`、`*.h5`、`*.ckpt`
- 本地数据库：`*.db`、`*.sqlite`
- CSV、日志、临时文档：`*.csv`、`*.log`、`tmp_*`
- 前端依赖和构建产物：`node_modules/`、`dist/`
- Java 构建产物：`target/`
- Python 缓存和虚拟环境：`__pycache__/`、`.venv/`
- IDE 与系统文件：`.idea/`、`.vscode/`、`.DS_Store`

发布前建议执行：

```bash
git status --short
git ls-files | grep -E '\.(iq|pth|pt|h5|ckpt|log|db|sqlite|npy|npz)$'
```

确认没有数据文件、模型文件、日志和数据库进入提交后，再推送到 GitHub。

## 注意事项

- 不要提交真实数据库、采集数据、训练数据和模型权重。
- 不要提交包含账号、密码、Token、内网地址等敏感信息的本地配置。
- 前端 `.env.local` 属于本地配置，默认不发布。
- 如果模型文件必须共享，建议使用 GitHub Release、对象存储或网盘，并在 README 中提供下载说明。
