# Maya Report Maker

Maya 上でモデルの進捗レポート画像を自動生成するツールです。  
モデルを複数アングルで複製・配置し、テクスチャや UV キャプチャを合成したスクリーンショットと  
「Today / Yesterday」比較画像を一括生成します。

---

## 動作環境

| Maya バージョン | Python | Qt |
|---|---|---|
| 2018 〜 2020 | 2.7 | PySide2 |
| 2022 〜 2024 | 3.x | PySide2 |
| 2025 〜 2026 | 3.x | PySide6 |

Windows 専用です。

---

## インストール

### 1. ファイルを Maya スクリプトディレクトリに配置する

`maya_report_maker.py` を Maya のユーザースクリプトフォルダにコピーします。

```
C:\Users\<ユーザー名>\Documents\maya\<バージョン>\scripts\
```

コピーするファイルは **`maya_report_maker.py` 1 ファイルのみ** です。  
`maya_report_maker_test.py` / `maya_bustup.py` は開発用のため不要です。

### 2. Maya のスクリプトエディタから起動する

Maya を起動し、**Python タブ**で以下を実行します。

```python
import importlib
import maya_report_maker
importlib.reload(maya_report_maker)
maya_report_maker.show()
```

### 3. シェルフに登録する（推奨）

上記スクリプトをシェルフボタンに登録しておくと、ワンクリックで起動できます。

1. スクリプトエディタで上記コードを入力します。
2. コードを選択した状態で **Ctrl + Shift + シェルフへドラッグ**（または中クリックドラッグ）します。
3. アイコン・ラベルを任意に設定して保存します。

---

## 全体フロー

```
1. シーンでオブジェクトを選択
2. [Create]              — アングル別の複製グループを生成
3. [Capture]             — UV レイアウトをキャプチャ（任意）
4. Report Text を入力
5. [Generate Text Plane] — テキスト 3D プレーンを生成
6. [PrintScreen]         — レポート画像を書き出す
```

---

## アングルセレクター

ウィンドウ上部に表示されるドラッグ＆ドロップ式のチップ UI です。

- **Active（左）**: Create 時に複製するアングルの行。最大 3 行。
- **excluded（右）**: 使用しないアングル置き場。
- チップをドラッグして Active ↔ excluded 間、または行内で並び替えられます。
- **0°** チップは前面固定表示で、削除・移動はできません。

---

## Create — 回転モデルを生成する

1. シーンでモデルを選択します。
2. **[Create]** を押すと選択オブジェクトが複製され、`reportGroup#` としてグループ化されます。
3. Active に設定した各アングルで複製・回転し、front カメラの画角に合わせて自動配置されます。
4. 元のオブジェクトは非表示になり、テクスチャが自動収集されます。

> 階層を持つオブジェクトはルートノードのみ複製されます。子オブジェクトはそのルート内に含まれます。

---

## Open UV Editor / Capture — UV をキャプチャ

1. **[Open UV Editor]** で Maya の UV エディタを開きます。
2. **[Capture]** を押すと半透明オーバーレイが表示されます。
3. キャプチャしたい範囲をドラッグして選択します。
4. キャプチャ完了後、サムネイルが表示されます。サムネイルをクリックすると全画面表示されます。

---

## Report Text — 進捗情報の入力

| 項目 | 説明 |
|---|---|
| Scene Name | 現在のシーンファイル名から自動入力 |
| Staff Name | 作業者名 |
| Deadline | 納品日。右の色ボタンでテキスト色を変更可能 |
| 動的行 | Model / UV / Texture / Setup などの進捗テキスト |

### 動的行の操作

| ボタン | 動作 |
|---|---|
| カラーボタン（左端） | その行のテキスト色を変更 |
| `+` ボタン | 1 行下に空行を挿入 |
| `-` ボタン | その行を削除 |
| **Reset** | すべての行と Deadline を初期値に戻す |

### 日付のカレンダー入力

`yyyy/MM/dd` 形式の日付が含まれるフィールドをクリックすると、カレンダーポップアップが表示されます。

- 日付をクリックするとフィールドに反映されます。
- **[add late]** ボタンを押すと `(late yyyy/MM/dd)` を末尾に追記できます。

---

## Generate Text Plane — テキストを生成

**[Generate Text Plane]** を押すと、Report Text の内容からテクスチャ画像を生成し、  
以下の 3 つのポリゴンプレーンをシーンに配置します。

| ノード名 | 内容 |
|---|---|
| `reportTextPlane1` | 進捗テキスト全体 |
| `reportTextPlane2` | 「Today」ラベル |
| `reportTextPlane3` | 「Yesterday」ラベル |

- `reportGroup1` の高さを基準にプレーンのサイズが決まります。
- 既にプレーンが存在する場合はテクスチャのみ更新されます。

---

## Reference Image — 参考画像（任意）

比較用の参照画像（コンセプトアート・仕様書など）を指定します。  
**[Browse]** でファイルを選択するか、パスを直接入力します。  
PrintScreen 時に Combined 画像の先頭に合成されます。

---

## Save Directory — 保存先

Combined レポート画像の保存先フォルダを指定します。  
デフォルトは Maya プロジェクトの `dailyreport/` フォルダです。  
**[Browse]** で別のフォルダを選択できます。

---

## Composite オプション

| チェックボックス | 説明 |
|---|---|
| Composite textures | モデルのテクスチャ画像をレポート右上に合成する |
| Composite UV capture | UV キャプチャ画像をレポート右上に合成する |

---

## PrintScreen — レポート画像を書き出す

**[PrintScreen]** を押すと以下の処理が順番に実行されます。

1. front カメラをシーン全体に合わせて自動調整し、コンテンツを左寄せで配置します。
2. Playblast で 1920px 幅の画像を撮影します。
3. テクスチャ・UV キャプチャをレポート右上に合成します。
4. **Today 版**（`_td.png`）と **Yesterday 版**（`_yd.png`）を保存します。
5. 参照画像 + Today + 前日レポートを縦連結した **Combined 画像**を生成します。

処理完了後、保存されたファイルのパスと「Open Folder」ボタンを含むダイアログが表示されます。

### 出力ファイル一覧

| ファイル | 内容 |
|---|---|
| `dailyreport/<シーン名>_<日付>.png` | メインのレポート画像 |
| `dailyreport/dailyreport_<シーン名>_<日時>_td.png` | Today バックアップ |
| `dailyreport/dailyreport_<シーン名>_<日時>_yd.png` | Yesterday バックアップ |
| `dailyreport/dailyreport_<シーン名>_combined_<日付>.png` | Combined 比較画像 |

すべて Maya プロジェクトの `dailyreport/` フォルダ（または指定した保存先）に保存されます。

---

## 言語切り替え

ウィンドウ右上の **EN / JP** ボタンで UI の言語を切り替えられます。  
設定は Maya を再起動しても保持されます。

---

## 設定の永続化

ウィンドウを閉じると以下の設定が自動保存されます（Maya の optionVar に格納）。

- Staff Name
- Deadline のテキストと色
- 動的行のラベル・値・色
- アングルセレクターの配置（Active 行 / excluded 角度）
- Composite テクスチャ / UV のチェック状態
- 言語設定

---

## ファイル構成

```
maya_report_maker.py        本番版（これだけ配置すれば使用可能）
maya_report_maker_test.py   開発・テスト用（通常は不要）
maya_bustup.py              バストアップ機能モジュール（開発中・通常は不要）
```

---

## ライセンス

MIT License
