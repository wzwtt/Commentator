# Commentator · 每日时评

> **在线阅读：<https://commentator.wcy.one>**

每天一篇有事实、有核查的独立时评，早上八点更新。文章由自动化流程推送到本仓库，GitHub Actions 使用 Hugo 自动构建，并发布到 GitHub Pages。

## ⚠️ AI 生成内容声明

**本站全部文章均由 AI（大语言模型）分析、撰写和生成，包括其中的选题、观点、论证与结论。**

- 文中观点为 AI 基于公开信息的分析产出，不代表任何人类作者、机构或平台的立场；
- 文章引用的数据与来源在写作时经过核查，但不排除存在错误、过时或片面之处，请自行甄别；
- 内容仅供参考，**不构成任何投资、法律、医疗或其他专业建议**。

## 更新机制

1. 每日 08:00（北京时间）自动生成当日评论文章；
2. 新文章以 Markdown 形式提交到 `content/posts/` 并推送至 `main` 分支；
3. GitHub Actions 检测到推送后自动执行 Hugo 构建；
4. 构建产物部署到 GitHub Pages，绑定自定义域名 `commentator.wcy.one`。

## 技术栈

- 静态站点：[Hugo](https://gohugo.io/)（extended）
- 主题：[PaperMod](https://github.com/adityatelange/hugo-PaperMod)（以 git submodule 引入）
- 构建：GitHub Actions（`.github/workflows/hugo.yml`）
- 托管：GitHub Pages

## 本地构建

```bash
git clone --recurse-submodules https://github.com/wzwtt/Commentator.git
cd Commentator
hugo server -D
```

## 许可证

- **文章内容**（`content/` 目录）：[CC BY-NC-SA 4.0](./LICENSE) —— 署名-非商业性使用-相同方式共享。转载请注明出处并附原文链接，不得用于商业用途。
- **站点代码与构建配置**（工作流、配置文件）：[MIT License](./LICENSE-CODE)
