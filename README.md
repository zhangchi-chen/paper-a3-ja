# paper-a3-ja

[English](#english) · [日本語](#日本語) · [Sample PDF / 出力例](examples/reading-a3-ja.pdf) · [中文版](https://github.com/zhangchi-chen/paper-a3-zh)

**English paper on the left, Japanese translation and notes on the right.**  
**左に英語の原文、右に日本語訳と解説。**

[![A landscape A3 page with five numbered notes on the sample mean / 標本平均を題材にした A3 横の対訳例。左右の番号が対応しています。](examples/preview.png)](examples/reading-a3-ja.pdf)

## English

`paper-a3-ja` is a Codex skill for reading English research papers in Japanese. Each landscape A3 sheet keeps the original PDF page on the left. Match a number in the margin to its Japanese translation and explanation on the right. When the notes need more space, the next sheet repeats the same source page.

Codex explains definitions, theorems, figures and tables individually. It walks through proofs step by step, preserves equation numbers and gives the English term alongside its first Japanese translation.

### Install

You need Codex, Git and Python 3.10 or later. Run these commands in the Python environment you use with Codex. If you set `CODEX_HOME`, clone into its `skills/paper-a3-ja` directory instead.

```sh
python -m pip install "PyMuPDF>=1.26" "matplotlib>=3.8"
git clone https://github.com/zhangchi-chen/paper-a3-ja.git "$HOME/.codex/skills/paper-a3-ja"
```

Restart Codex, attach an English PDF and try this prompt. The skill covers the whole paper by default. You can specify a page range, your background or a proof to explore in detail.

> Use `$paper-a3-ja` to prepare a landscape A3 reading copy of this paper. Keep the English original on the left and add Japanese translations and notes on the right. Explain where the proof uses each assumption.

### Files and checks

- [`reading-a3-ja.pdf`](examples/reading-a3-ja.pdf) has bookmarks for the original pages and supports links between pages.
- [`notes.md`](examples/notes.md) collects the Japanese notes by source page. To revise the PDF, edit the working file `notes.json` and render again.
- Codex reads, translates and reviews the paper. The local Python script handles layout and checks the source file hash, page order, registered items and links. Check scans and complex formulas against the original. Inline math uses MathText.
- The default font is bundled with PyMuPDF. For a different Japanese typeface, set `PAPER_A3_JA_FONT` to the path of a local Japanese font file before rendering.

[Workflow and file format (Japanese)](SKILL.md) · [Original Chinese edition](https://github.com/zhangchi-chen/paper-a3-zh)

## 日本語

`paper-a3-ja` は、英語論文を日本語で読み解くための Codex スキルです。A3 横の用紙の左側に PDF の原ページを配置し、右側に日本語訳と解説を添えます。欄外の番号をたどると、原文と訳注を見比べられます。訳注が収まらない場合は、次の用紙にも同じ原ページを表示します。

定義、定理、図、表には、それぞれ個別の解説を付けます。証明は推論の流れに沿って段階ごとに説明し、式番号は原文のまま残します。専門用語には初出時に英語を併記します。

### インストール

Codex、Git、Python 3.10 以上が必要です。Codex で使う Python 環境で以下を実行してください。`CODEX_HOME` を設定している場合は、その配下の `skills/paper-a3-ja` にクローンしてください。

```sh
python -m pip install "PyMuPDF>=1.26" "matplotlib>=3.8"
git clone https://github.com/zhangchi-chen/paper-a3-ja.git "$HOME/.codex/skills/paper-a3-ja"
```

Codex を再起動し、英語論文の PDF を添付して、次のように依頼します。通常は論文全体が対象です。ページ範囲、読者の予備知識、詳しく読みたい証明も指定できます。

> `$paper-a3-ja` を使って、この論文の A3 横の対訳版を作ってください。左に英語の原文、右に日本語訳と解説を配置し、証明のどこで各仮定を使うのかを説明してください。

### 出力と確認

- [`reading-a3-ja.pdf`](examples/reading-a3-ja.pdf) には原文のページごとにしおりが付きます。訳注から関連ページへのリンクも設定できます。
- [`notes.md`](examples/notes.md) は原文のページごとに訳注をまとめた Markdown ファイルです。PDF を改訂するときは作業用の `notes.json` を編集して再出力します。
- 読解、翻訳、内容の確認は Codex が行います。ローカルで動く Python スクリプトが組版を行い、原文のハッシュ値、ページ順、登録項目と訳注の対応、リンクを検査します。スキャン画像や複雑な数式は原文と照合してください。行内数式には MathText を使います。
- 標準では PyMuPDF 同梱のフォントを使います。別の日本語書体を使う場合は、組版前に環境変数 `PAPER_A3_JA_FONT` にローカルのフォントファイルのパスを指定してください。

[訳注の作成手順とファイル形式](SKILL.md) · [中国語版](https://github.com/zhangchi-chen/paper-a3-zh)
