# pokemon-type-classification

ポケモンの画像からタイプを予測する画像分類モデルを PyTorch で作るプロジェクト。
[PokeAPI](https://pokeapi.co/) から取得した「ポケモンの画像 ↔ タイプ」の対応を教師データにして学習し、
任意の画像を渡すとタイプを予測する。

## 目次

- [ゴール](#ゴール)
- [使用技術](#使用技術)
- [セットアップ](#セットアップ)
- [データ](#データ)
- [問題設定](#問題設定)
- [進め方（ロードマップ）](#進め方ロードマップ)
- [ディレクトリ構成](#ディレクトリ構成)
- [結果](#結果)
- [参考](#参考)

## ゴール

- 画像 1 枚を入力すると、そのポケモンのタイプ（例: `fire`, `fire / flying`）を予測できる
- シンプルな CNN → データ拡張 → 転移学習 の順に改善し、各段階で精度がどれだけ変わったかを記録する

## 使用技術

| 用途 | ライブラリ |
| ---- | ---------- |
| モデル・学習 | PyTorch, torchvision |
| データ取得 | PokeAPI |
| データ処理 | NumPy, pandas |
| 評価 | scikit-learn |
| 可視化 | matplotlib, seaborn |
| 実験環境 | JupyterLab |

Python 3.14（Homebrew）で動かす前提。バージョンは `requirements.txt` を参照。

## セットアップ

```sh
# .venv を作り、requirements.txt のライブラリを入れる
make setup

# JupyterLab を起動する
make dev
```

## データ

### 取得元

PokeAPI の次のエンドポイントを使う。

| 取得するもの | エンドポイント | 使うフィールド |
| ------------ | -------------- | -------------- |
| タイプ | `GET /api/v2/pokemon/{id}` | `types[].type.name` |
| 画像 | 同上 | `sprites.other["official-artwork"].front_default` |

- 取得したデータは `data/` に保存する（`.gitignore` 済み）
- PokeAPI は同じリソースを何度も取りに行かないこと（ローカルにキャッシュすること）を求めているので、一度取得した画像・JSON は再取得しない

### データの形

<!-- TODO: 取得スクリプトを作ったら、保存形式（CSV の列など）を書く -->

```
data/
├── images/        # {id}.png
└── labels.csv     # id, name, type1, type2
```

### 注意点

- ポケモンの画像は著作物なので、このリポジトリには含めない。学習用途のみで扱う
- 対象範囲（全国図鑑の何番まで / リージョンフォーム・メガシンカを含めるか）は TODO

## 問題設定

- タイプは全 18 種類（`normal`, `fire`, `water`, ... `fairy`）
- 1 匹のポケモンは **1 つか 2 つ** のタイプを持つ
  → 「18 クラスから 1 つ選ぶ」ではなく、「18 タイプそれぞれについて持っているかを判定する」**マルチラベル分類**として扱う

| 項目 | 方針 |
| ---- | ---- |
| 出力層 | 18 ユニット + sigmoid（各タイプを持つ確率） |
| 損失関数 | `BCEWithLogitsLoss` |
| 予測 | 確率が閾値以上のタイプを出力。上位 2 つまでに絞る |
| 評価指標 | TODO（候補: 完全一致率、タイプごとの F1、第 1 タイプの正解率） |

<!-- TODO: タイプごとのデータ数の偏り（例: water は多く ice は少ない）を集計して、対策が要るか判断する -->

## 進め方（ロードマップ）

各ステップで同じ評価指標を使い、前のステップからの改善幅を [結果](#結果) に記録する。

### Step 0. データ準備

- [ ] PokeAPI から画像とタイプを取得して `data/` に保存する
- [ ] 学習 / 検証 / テストに分割する（比率: TODO）
- [ ] タイプごとのデータ数を可視化する

### Step 1. シンプルな CNN（ベースライン）

- [ ] 畳み込み層を数層重ねただけの CNN を自作する
- [ ] 学習曲線（loss / 精度）を描き、過学習の具合を確認する

### Step 2. データ拡張

- [ ] torchvision の transforms で画像を水増しする（候補: 左右反転、回転、色調の変化、ランダムクロップ）
- [ ] Step 1 との精度差を確認する

<!-- 色調の変化はタイプの手がかり（炎=赤、水=青など）を壊す可能性があるので、入れる・入れないで比較したい -->

### Step 3. 転移学習

- [ ] ImageNet で学習済みの ResNet などを使い、最後の層を 18 タイプ用に付け替える
- [ ] 最終層だけ学習する場合と、全体を微調整（ファインチューニング）する場合を比較する

### Step 4. 推論

- [ ] 任意の画像ファイルを渡すとタイプを出力する仕組みを作る（Notebook の関数 or CLI: TODO）

## ディレクトリ構成

<!-- TODO: 実装が進んだら実態に合わせて更新する -->

```
.
├── data/          # 取得した画像・ラベル（git 管理外）
├── notebooks/     # 各ステップの実験用 Notebook
├── src/           # Notebook から使う共通コード（データ取得・Dataset・モデル定義など）
├── models/        # 学習済みの重み（*.pth、git 管理外）
├── Makefile
└── requirements.txt
```

## 結果

| Step | モデル | データ拡張 | 指標 1 | 指標 2 | メモ |
| ---- | ------ | ---------- | ------ | ------ | ---- |
| 1 | Simple CNN | なし | - | - | |
| 2 | Simple CNN | あり | - | - | |
| 3 | ResNet（転移学習） | あり | - | - | |

## 参考

- [PokeAPI ドキュメント](https://pokeapi.co/docs/v2)
- [PyTorch Tutorials](https://pytorch.org/tutorials/)
- [torchvision.transforms](https://pytorch.org/vision/stable/transforms.html)
- [torchvision.models](https://pytorch.org/vision/stable/models.html)
