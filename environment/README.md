# 系统运行环境依赖

本目录用于放置系统运行所依赖的**中间件**与**数据库**等运行时组件（安装包、离线包、配置模板等）。

## 架构划分

| 目录 | 适用架构 |
|------|----------|
| [`x86/`](x86/) | x86_64 / amd64 |
| [`arm/`](arm/) | aarch64 / arm64 |

每个架构目录下再按用途拆分：

- `middleware/` — 中间件（如消息队列、缓存、网关、反向代理等）
- `databases/` — 数据库及相关存储组件

## 放置约定

- **只提交目录结构与说明文档**；体积较大的二进制/安装包默认不入库（见本目录 `.gitignore`）。
- 若需共享离线包，优先使用 Release / 对象存储 / 内网制品库，并在对应 README 中写明获取方式与校验信息。
- 与 Python 虚拟环境（`.venv` / `env/`）无关；应用配置仍使用仓库根目录的 `.env` / `.env.example`。

## 目录树

```text
environment/
├── README.md
├── .gitignore
├── x86/
│   ├── README.md
│   ├── middleware/
│   │   └── README.md
│   └── databases/
│       └── README.md
└── arm/
    ├── README.md
    ├── middleware/
    │   └── README.md
    └── databases/
        └── README.md
```
