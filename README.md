# 计算光学 / Computational Optics

《计算光学》是一本包含公式、插图和 Python 示例的双语电子书。中文版与英文版由 mdBook 分别构建，并发布到同一个 GitHub Pages 站点。

The repository contains a bilingual, code-oriented introduction to computational optics. Separate Chinese and English mdBook builds are published as one GitHub Pages site.

## 在线阅读 / Read online

- 入口 / Landing page: <https://inspiration-overflow.github.io/computational-optics/>
- 中文版: <https://inspiration-overflow.github.io/computational-optics/zh/>
- English: <https://inspiration-overflow.github.io/computational-optics/en/>

## 本地构建 / Build locally

安装 mdBook 0.4.52 和 [uv](https://docs.astral.sh/uv/)，然后运行：

Install mdBook 0.4.52 and [uv](https://docs.astral.sh/uv/), then run:

```console
cargo install mdbook --version 0.4.52 --locked
uv run python scripts/build_books.py
```

完整站点会写入 `site/`。使用本地 HTTP 服务检查相对链接：

The complete site is written to `site/`. Use a local HTTP server to inspect it:

```console
uv run python -m http.server 8000 --directory site
```

打开 <http://localhost:8000/>。

## 运行代码测试 / Run code tests

```console
uv sync --locked
uv run pytest -q
```

重新生成验证图片：

```console
uv run python scripts/generate_chapter_validation.py
```

该命令会改写 `figures/`，只应在需要更新计算结果时执行。

## 目录

- `books/zh`、`books/en`：双语 mdBook 正文与配置。
- `figures`：两种语言共用的图片。
- `src/optics_examples`：配套 Python 实现。
- `tests`：代码、正文代码块、图片和站点结构测试。
- `scripts/build_books.py`：组合双语发布站点。

## 许可证 / Licenses

- 正文与图片 / Text and figures: [CC BY 4.0](LICENSE-CONTENT)
- 代码 / Code: [MIT](LICENSE)