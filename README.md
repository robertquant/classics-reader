# 本地古籍阅读与检索原型

这是一个本地运行的古籍读书网站原型，第一版支持直接导入
[`chinese-poetry/chinese-poetry`](https://github.com/chinese-poetry/chinese-poetry)
仓库里的 JSON 数据。

## 功能

- SQLite 本地数据库
- FTS5 全文检索
- 可选 jieba 中文分词辅助索引
- 书库列表
- 书籍详情和章节阅读
- 精确搜索和全文搜索
- 导入 chinese-poetry 数据

## 快速启动

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/init_db.py
python scripts/import_samples.py
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

如需更好的中文分词索引，可额外安装：

```bash
pip install jieba
```

如果 PyPI 访问慢，可以使用清华源安装：

```bash
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
```

也可以设置为当前用户默认源：

```bash
pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple
```

访问：

```text
http://127.0.0.1:8000
```

## 导入 chinese-poetry

先下载仓库：

```bash
git clone --depth 1 https://github.com/chinese-poetry/chinese-poetry.git data/sources/chinese-poetry
```

导入少量数据试用：

```bash
python scripts/import_chinese_poetry.py data/sources/chinese-poetry --limit 500
```

导入更多数据：

```bash
python scripts/import_chinese_poetry.py data/sources/chinese-poetry --limit 10000
```

不加 `--limit` 会尝试导入支持目录下的所有数据，首次测试不建议这么做。

## 数据库

数据库文件位于：

```text
db/classics.sqlite
```

需要重建时可以删除该文件后重新运行导入脚本。
