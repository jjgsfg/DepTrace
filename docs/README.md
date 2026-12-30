# 开源软件基础课程大作业文档源文件与排版说明

本目录包含参照大连理工大学论文模板版式排版的课程大作业文档、PDF、正文源文件和可复现的排版脚本。

| 文件 | 说明 |
|---|---|
| `DepTrace_开源软件基础课程大作业.docx` | Word 成稿，含封面、摘要、Abstract、目录、六章正文、结论、参考文献、附录和致谢 |
| `DepTrace_开源软件基础课程大作业.pdf` | 由 DOCX 转换的打印审阅版，共 52 页 |
| `thesis/*.md` | 正文分章源文件，支持 `{{cite:key}}`、`{{FIG:...}}`、`{{TABLE:...}}`、`{{EQ:...}}` 等指令 |
| `thesis_assets.py` | 参考文献、图表标题、表格内容和图形注册表 |
| `build_thesis.py` | DOCX 生成器：三节页面、页眉页脚、罗马/阿拉伯页码、三线表、图题、公式和引用编号 |
| `map_toc_pages.py` | 读取 PDF，逐页匹配标题并生成静态目录页码 |
| `toc_entries.json` / `toc_pages.json` | 目录条目与最终页码映射 |
| `thesis_abstract_zh.txt` / `thesis_abstract_en.txt` | 中英文摘要文本 |

## 排版流程

生成 DOCX 时需要工作目录为本仓库根目录：

```powershell
python docs/build_thesis.py --pages docs/toc_pages.json
```

然后使用 Word/LibreOffice 将 `docs/DepTrace_开源软件基础课程大作业.docx` 转为 PDF。目录是静态条目而非需要手动更新的 Word 域；如果修改正文导致分页变化，需要重新计算目录页码：

```powershell
python docs/map_toc_pages.py --pdf docs/DepTrace_开源软件基础课程大作业.pdf
python docs/build_thesis.py --pages docs/toc_pages.json
```

再次转换 PDF，并重复页码映射直到两次结果一致。当前提交的 DOCX/PDF 已通过一次一致性检查。

## 版式

- A4 纸，上下左右页边距 3.5/2.5/2.5/2.5 cm；页眉 2.5 cm，页脚 2 cm。
- 封面不编页码；摘要、Abstract、目录为前置部分，使用罗马数字 I–IV；正文从“引言”开始重新编号为 1。
- 页眉为论文中文题目，页脚居中；正文宋体小四、1.25 倍行距、首行缩进 2 字符；章标题黑体小三，节标题黑体四号，三级标题黑体小四。
- 图表按章编号，表题在上、图题在下；参考文献采用 GB/T 7714 风格，并按正文首次出现顺序编号，正文引用以上标方括号显示。
- 正文 47 页（不含封面和 4 页前置部分），完整排版共 52 页。

## 个人信息

封面标题已改为“开源软件基础课程大作业”，并填写学生姓名“陈子杨”、学号“20242081336”、指导教师“任志磊”，组员信息为“1 人（独立完成）”，完成日期为 2026 年 12 月 30 日。评阅教师按评阅前状态留空。其余正文、图表、数据、引用和版式均已完成。
