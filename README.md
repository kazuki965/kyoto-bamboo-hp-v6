# 京の竹活用推進協議会 — HPプロトタイプ v6.2（申請資料・制度構成確認版）

> **NOTE**: 協議会用デザインプロトタイプ。仕様はFIX前のため変更されることがあります。

## 概要

京の竹活用推進協議会の公式HPプロトタイプ。テイスト案#2（v2）をベースにした全6ページ構成。
和の余白＋大判フォトジャーナリズム的デザイン。

2026-08-04版では、申請様式V2をもとに制度説明と申請ページを更新。旧案の「原竹認証／製品認証」「PREMIUM／ECO」および未確定金額・サンプル実績を削除した。

## デザイン特徴

- **カラー**：白 × 墨 × 日本赤
- **フォント**：Noto Serif JP / Noto Sans JP / Cormorant Garamond
- **レイアウト**：左右交互のChapter構造、フルスクリーンオーバーレイメニュー
- **印象**：refined、静謐、京都の品格

## ページ構成

1. トップ（参加対象別の入口、協議会についてを含む）
2. 参加を検討する方へ（竹林整備・竹材供給／京都産竹の利活用）
3. 認証制度（事業体認定登録 → 竹材認証1型・2型）
4. 申請・ダウンロード（様式1〜9、記録簿、制度文書の掲載状況）
5. 活動・お知らせ
6. 京都の竹について（トップ・フッターから案内）

## 確定待ちの要素

- 申請受付開始日と提出方法
- 申請書類様式集V2・分別管理／出荷記録簿の公開可否
- 研修・能力判定マニュアルの公開範囲
- 認証制度規約
- 各種費用表
- 委員、事務局、連携機関、問い合わせ先の正式表記

## ローカル確認

```
python -m http.server 8766
```
→ ブラウザで `http://localhost:8766`

## Unsplash公式APIによる画像選定

第三者MCPは使わず、`tools/unsplash_picker.py` からUnsplash公式APIへ直接接続する。Access KeyはHTML・JavaScript・Gitへ入れない。

1. かずきがUnsplashでAppとAccess Keyを手動発行する。
2. `C:\ProgramData\readyon\unsplash.env` を手動作成し、次の1行を設定する。

   `UNSPLASH_ACCESS_KEY=発行したAccess Key`

3. 候補を検索する。

   `powershell -ExecutionPolicy RemoteSigned -File tools\run_unsplash.ps1 search "Kyoto bamboo forest" --orientation landscape`

4. 表示された写真IDから採用画像を確定する。

   `powershell -ExecutionPolicy RemoteSigned -File tools\run_unsplash.ps1 select 写真ID`

採用画像の公開情報は `data/unsplash-images.json` に保存される。サイト掲載時はこのファイルの画像URLをhotlinkし、撮影者名・Unsplash・撮影者プロフィールへのリンクを表示する。検索キャッシュ、API利用履歴、`.env` はGit対象外。

安全上の内部上限は20リクエスト／実行、40リクエスト／時。Unsplash側の残数が5以下になった場合は停止する。
