# ぽこフレ 開発ツール用 手話認識APIマニュアル

手話で「しんかんせん」と伝えたら、画面に「新幹線」と表示してみましょう。ぽこフレがスマホのカメラ映像から手話を認識すると、ツールのJavaScriptに次のような結果が届きます。

```json
{
  "surface": "しんかんせん",
  "text": "新幹線",
  "source": "sign"
}
```

**言葉に応じて動作を変えるときは `surface`、認識した言葉をそのまま画面に出すときは `text`** が便利です。どちらも `window.onRecognitionResult` で受け取れます。

対象は、ぽこフレのツール一覧にある「開発ツール」です。Android版 V3.4.0（340）とiOS版 V3.6.0（360）の本番アプリの実装に基づいています。両OSのJavaScript APIは `1.0.0` です（2026年12月16日確認）。

**掲載コードの利用条件**　非営利目的なら自由に利用・改変できます。非営利で再配布・公開する場合は、改変の有無にかかわらず[ライセンス全文](../LICENSE.md)を添えてください。商用利用には、事前に[ぽこぽ合同会社](https://pocopo.jp/#contact)へのお問い合わせと許諾の取得が必要です。

| やりたいこと | 参照先 |
| --- | --- |
| PCとスマホを初めてつなぐ | [開発キットの起動と接続](../README.md#サンプルを試す) |
| 自分のツールを追加して試す | [手話を文字で表示する](#手話を文字で表示する) |
| 結果の項目や届くタイミングを調べる | [認識結果と表示通知](#認識結果と表示通知) |
| 指文字で伝えた言葉を受け取りたい | [指文字の認識結果と判定](#指文字の認識結果と判定) |
| 対応機能を確認する、読み上げる、設定を保存する | [アプリの機能を呼び出す](#アプリの機能を呼び出す) |
| 同梱サンプルを改造する | [言葉に合わせて画像や文字を変える](#言葉に合わせて画像や文字を変える) |
| 通常の手話ツールとの違いを確認する | [開発ツールで扱えるデータと制限](#開発ツールで扱えるデータと制限) |
| 表示や読み上げに困った | [困ったとき](#困ったとき) |

## 手話を文字で表示する

開発PCのPythonサーバーは、HTMLやJavaScriptなどのファイルをスマホに配ります。受け取ったコードはぽこフレの中で動きます。アプリが認識のたびに関数を呼ぶので、開発者がカメラを制御したり、Pythonサーバーに認識結果を問い合わせたりする必要はありません。

### 1. HTMLを用意する

キットの `tools.json` と同じ場所に `sign_text` フォルダを作ります。その中に `index.html` を作り、次のコードをUTF-8で保存してください。コードはこの1ファイルで動きます。

```html
<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>手話を文字で表示</title>
  <style>
    body { font-family: sans-serif; text-align: center; padding: 1rem; }
    #word { font-size: 2rem; font-weight: bold; overflow-wrap: anywhere; }
    button { font: inherit; padding: 0.7rem 1rem; }
  </style>
</head>
<body>
  <p id="notice">準備中です</p>
  <p id="word" aria-live="polite"></p>
  <p>読み　<span id="reading"></span></p>
  <button type="button" id="demo" hidden>「新幹線」の例を試す</button>

  <script>
    const notice = document.getElementById('notice');
    const word = document.getElementById('word');
    const reading = document.getElementById('reading');

    window.onOverlayShown = ({ apiInfo }) => {
      if (apiInfo.environment === 'development') {
        notice.textContent = '手話で伝えてください';
      }
    };

    window.onRecognitionResult = ({ surface, text, source }) => {
      // 指文字で伝えた言葉も、認識されると source は 'sign' になる
      if (source !== 'sign') return;
      word.textContent = text || surface;
      reading.textContent = surface;
    };

    // PCのブラウザで直接開いたときだけ、練習用のボタンを表示する
    if (!window.AndroidOverlay) {
      notice.textContent = 'サンプルデータで表示を確認できます';
      const demo = document.getElementById('demo');
      demo.hidden = false;
      demo.onclick = () => {
        window.onRecognitionResult({
          surface: 'しんかんせん', text: '新幹線', source: 'sign'
        });
      };
    }
  </script>
</body>
</html>
```

**まずPCで確認できます。** 保存した `sign_text/index.html` をブラウザで開き、**「新幹線」の例を試す** を押します。「新幹線」と「読み　しんかんせん」が出れば、受け取ったデータを表示する処理は動いています。このボタンはテスト用の値を関数に渡します。実際の手話認識はスマホで試します。

### 2. ツール一覧に登録する

[tools.json](../tools.json) に `sign_text` の項目を追加します。初期状態の「画像を表示」を残し、同じアイコンを使った例です。すでにほかのツールを登録している場合は、配列の末尾に2件目の `{ ... }` だけを追加してください。前の項目との間にはカンマが必要です。

```json
[
  {
    "id": "exsample1",
    "name": "画像を表示",
    "icon": "tool_catalog/assets/image-display.jpg",
    "shared": ["shared/fuzzy-match.js"]
  },
  {
    "id": "sign_text",
    "name": "手話を文字で表示",
    "icon": "tool_catalog/assets/image-display.jpg"
  }
]
```

`id` とフォルダ名は大文字・小文字も含めて一致させます。アイコンの指定方法やファイルの上限は [README.txt の「ツールを追加する」](../README.txt) を参照してください。

### 3. スマホで試す

1. [開発キットを起動](../README.md#pcでサーバーを起動する)し、初回は[QRコードでPCを登録](../README.md#スマホで手話を試す)します。ぽこフレのホームでカメラを起動します。
2. Androidは「ツール」、iPhoneは「手話ツール」を開きます。PCのQRコード画面で **「編集後の再読み込み」** を押し、一覧の一番下の「開発ツール」から「手話を文字で表示」を選びます。
3. 「手話で伝えてください」と出たら、スマホに向かって手話をして、両手をカメラの画角から下ろします。認識に応じて第一候補と読みが表示されます。

HTMLやJavaScriptを編集したら保存し、もう一度「編集後の再読み込み」を押します。開いているツールが新しく読み込まれます。同じ接続で作業を続ける間、サーバーの再起動やQRコードの読み直しは不要です。

## 認識結果と表示通知

アプリから呼び出してほしい関数を `window` に登録します。これを「コールバック」と呼びます。どちらの引数も **JavaScriptのオブジェクト** なので、そのままプロパティを参照します。

### `window.onRecognitionResult(result)`

開発ツールの表示準備ができ、アプリが前面にあるときに、新しく認識した結果が届きます。引数 `result` の項目は次の3つです。

| 項目 | 型 | 例 | 使い方 |
| --- | --- | --- | --- |
| `surface` | 文字列 | `"しんかんせん"` | 変換前の読み。言葉と画像の対応を決めるときに使います。数字を含むこともあります。 |
| `text` | 文字列 | `"新幹線"` | 変換の第一候補。候補がない場合など、読みと同じ値になることがあります。 |
| `source` | 文字列 | `"sign"` | ぽこフレの認識機能から届いたことを示す固定値。指文字の場合も `"sign"` です。 |

- ツールを開く前やバックグラウンド中の結果は、表示時にまとめて届きません。再読み込み後も新たに手話をして確認してください。
- 同じ言葉をもう一度認識すると、同じ内容が再び届くことがあります。履歴を作る場合は、受け取るたびにツール側で追加します。
- 結果を画面に出すときは `textContent` を使います。文字列に含まれる記号もそのまま表示できます。
- `<script type="module">` の中でも `window.onRecognitionResult = ...` と書きます。同じ名前にもう一度代入すると前の処理を置き換えます。文字と画像の両方を変えるなら、1つの関数から両方の処理を呼びます。

### 指文字の認識結果と判定

**指文字で伝えた言葉も、ぽこフレが認識すると `onRecognitionResult` で受け取れます。** ただし、Android版・iOS版ともに、開発ツールでは指文字を使ったかどうかは判別できません。

たとえば、手話で「猫」を表した場合と、指文字で「ね」「こ」とつづった場合を考えます。どちらも「ねこ」とひとまとまりで認識され、第一候補が「猫」になったとき、届くデータは同じです。

```json
{
  "surface": "ねこ",
  "text": "猫",
  "source": "sign"
}
```

どちらの場合も猫の絵を出すには、`result.surface === 'ねこ'` で判定します。`result.source === 'fingerspelling'` が成立することはありません。読みの長さや、`surface` と `text` が同じかどうかからも、指文字かどうかは判断できません。

通常の手話ツールでは、`setRecognitionOptions()` で指文字判定を有効にし、判定結果が得られると次の3項目が追加されます。**開発ツールではこの設定はできず、3項目も届きません。**

| 通常の手話ツールで追加される項目 | 意味 |
| --- | --- |
| `isFingerspelling` | 指文字と判定したかどうか（`true` または `false`） |
| `fingerspellingProbability` | 認識した区間全体が指文字である確率（0〜1） |
| `fingerspellingDecisionThreshold` | 指文字と判定するためのしきい値 |

開発ツールで `result.isFingerspelling` を読むと `undefined` になります。`!result.isFingerspelling` で「指文字以外」と判定すると、指文字で伝えた言葉も含まれてしまいます。

### `window.onOverlayShown(info)`

ページが表示できる状態になると、そのページで1回呼ばれます。再読み込みで新しいページが作られると再び呼ばれます。アプリが前面に戻るたびに呼ばれるわけではありません。

| 項目 | 型 | 内容 |
| --- | --- | --- |
| `info.apiInfo` | オブジェクト | `getApiInfo()` のJSON文字列を解析したものと同じ構造です。 |
| `info.url` | 文字列 | アプリ内でページを表示するためのURLです。PCの接続先や、保存用の固定IDには使えません。 |

ページを閉じるときに `window.onOverlayHidden` が呼ばれることは、開発ツールでは保証されません。残したい設定は変更した時点で保存してください。

## アプリの機能を呼び出す

ツールからぽこフレの機能を使うときは、**AndroidでもiPhoneでも `window.AndroidOverlay`** を使います。ぽこフレがページに用意するオブジェクトで、追加のSDKは不要です。PCの通常のブラウザでは定義されません。

| メソッド | 戻り値 | 用途 |
| --- | --- | --- |
| `getApiInfo()` | JSON文字列 | アプリのバージョン、実行環境、実装済みの機能を調べる |
| `getCapabilities()` | JSON文字列 | 現在許可されている操作を調べる |
| `speakText(text)` | 真偽値 | 文字列を日本語で読み上げるよう依頼する |
| `stopSpeech()` | 真偽値 | 読み上げの停止を依頼する |
| `saveState(key, value)` | なし | 指定したキーに文字列を保存、上書きする |
| `loadState(key)` | 文字列または `null` | 保存した値を読む。未保存のキーでは `null` |
| `clearState(key)` | なし | 指定したキーの値を削除する |
| `requestClose()` | なし | 今の開発ツールを閉じ、一覧に戻るよう依頼する |
| `log(message)` | なし | 動作確認用の短いメッセージを記録する |

### 実行環境と権限の確認

`getApiInfo()` と `getCapabilities()` の戻り値は **JSON文字列** です。`JSON.parse()` でオブジェクトに変換します。以下は、開発ツールで認識結果を受け取る機能が使えるかを確認する例です。

```js
function canReceiveSigns() {
  const api = window.AndroidOverlay;
  if (!api?.getApiInfo || !api.getCapabilities) return false;

  const info = JSON.parse(api.getApiInfo());
  const caps = JSON.parse(api.getCapabilities());
  return info.environment === 'development'
    && info.features?.['recognition.result'] >= 1
    && caps.canUseTools === true;
}
```

`canReceiveSigns()` はこの例で定義した関数です。`true` でも、カメラの起動状態や手話が認識できたかどうかは分かりません。

**`getApiInfo()` の例（Android版）**

```json
{
  "schemaVersion": 1,
  "appVersion": "3.4.0",
  "displayVersion": "V3.4.0",
  "versionCode": 340,
  "distribution": "prod",
  "apiVersion": "1.0.0",
  "environment": "development",
  "features": {
    "recognition.result": 1,
    "speech.ja": 1,
    "state.storage": 1,
    "consent.permissions": 1
  }
}
```

- `schemaVersion` は返されるデータの形式、`apiVersion` はJavaScript APIの版です。`appVersion`・`displayVersion`・`versionCode` はアプリの版とビルド番号です。
- `distribution` はアプリの配布区分です。本番アプリで開発ツールを開くと、`distribution` は `"prod"`、`environment` は `"development"` になります。開発ツールかどうかは `environment` で判定します。
- iOS版には `platform: "ios"` も含まれます。Android版にはこの項目がないため、機能ごとに `features` を確認してください。
- `features` の数値は各機能の対応レベルです。キーにはドットが含まれるため、`info.features['speech.ja']` のように参照します。

| `features` のキー | レベル1で使える機能 |
| --- | --- |
| `recognition.result` | `onRecognitionResult` による認識結果の受信 |
| `speech.ja` | 日本語の読み上げと停止 |
| `state.storage` | ツールの設定の保存・読み出し・削除 |
| `consent.permissions` | `getCapabilities()` による利用権限の確認 |

**`getCapabilities()` の例（ツール利用時）**

```json
{
  "schemaVersion": 1,
  "canUseTools": true,
  "canRegisterSigns": false,
  "canUploadLearningData": false,
  "canSaveSignMemo": false
}
```

`canUseTools` はツールの利用可否です。開発ツールでは、手話の登録（`canRegisterSigns`）、学習データのアップロード（`canUploadLearningData`）、手話メモの保存（`canSaveSignMemo`）はすべて `false` です。表示サイズなど、ツール自身の設定は `saveState` で保存できます。

### 表示した言葉を読み上げる

最初の例の `</body>` の直前に次のコードを加えると、表示中の言葉をボタンで読み上げたり、途中で止めたりできます。

```html
<button type="button" id="speak">読み上げる</button>
<button type="button" id="stop">停止</button>
<script>
  const speakButton = document.getElementById('speak');
  const stopButton = document.getElementById('stop');
  const api = window.AndroidOverlay;

  speakButton.disabled = !api?.speakText;
  stopButton.disabled = !api?.stopSpeech;
  speakButton.onclick = () => {
    const label = document.getElementById('word').textContent;
    if (label) api.speakText(label);
  };
  stopButton.onclick = () => api.stopSpeech();
</script>
```

`speakText` には、空白だけではない文字列を渡します。上限はJavaScriptの `text.length` で500です。絵文字などは1文字で2以上になることがあります。空文字列、空白だけの文字列、上限を超える文字列、文字列以外の値を渡すと `false` が返ります。

`speakText` と `stopSpeech` の `true` は依頼を出せたことを示します。再生の開始や完了を通知する機能はありません。

### 再読み込み後も設定を使う

`key` と `value` には文字列を使います。たとえば表示設定をまとめて保存する場合は、`JSON.stringify` で文字列にし、読むときに `JSON.parse` で戻します。

```js
function saveFontSize(size) {
  const api = window.AndroidOverlay;
  if (!api) return false;
  try {
    const value = JSON.stringify({ size });
    api.saveState('display', value);
    return api.loadState('display') === value;
  } catch {
    return false;
  }
}

function loadFontSize() {
  try {
    const raw = window.AndroidOverlay?.loadState('display');
    const size = raw ? JSON.parse(raw).size : null;
    return size === 48 ? 48 : 32;
  } catch {
    return 32;
  }
}
```

最初の例で、ページを開いたときに `word.style.fontSize = loadFontSize() + 'px'` を実行します。利用者が大きな文字を選んだときに `saveFontSize(48)` を呼んでおくと、次の読み込みから48pxになります。設定を消すには `window.AndroidOverlay.clearState('display')` を呼びます。

- 保存先はスマホ内で、開発PCとの接続とツールの `id` ごとに分かれます。同じ接続・同じツールで再読み込みしても設定を使えます。再登録や `id` 変更後に以前の値を引き継ぐ前提にはしないでください。
- `saveState` には成功を示す戻り値がありません。上の例では保存直後に読み戻して確認しています。
- Android版ではWebViewの保存容量などの制限で例外が起きることがあります。iOS版では1ツールに256件まで保存できます。文字列の長さは `key.length` が256以下、`value.length` が1,000,000以下で、保存データ全体はJSON化後4,000,000バイトまでです。両OSで使う設定は小さく保ち、読めない場合の初期値を用意してください。

### 一覧に戻る・ログを残す

「終わる」ボタンを作る場合は、ボタンのクリック処理で `window.AndroidOverlay.requestClose()` を呼びます。PCとの接続は続くので、同じ一覧から再びツールを開けます。

`window.AndroidOverlay.log('画面を初期化しました')` は動作確認用です。Android版では `console.debug` に出力され、iOS版では直近のメッセージだけをアプリ内に保持します。PCのQRコード画面には表示されません。個人情報や認識結果をログに残さずに確認したい場合は、最初の例のように画面に表示します。

## 言葉に合わせて画像や文字を変える

同梱の「画像を表示」は、[exsample1/app.js](../exsample1/app.js) で次の順に処理しています。

1. `window.onRecognitionResult` で受け取った `surface` から、読みを取り出します。
2. `findBestRule` が [shared/fuzzy-match.js](../shared/fuzzy-match.js) を使い、`rules` の中で読みが近い項目を探します。
3. 一致する項目があれば、`jp` の文字と `image` の画像を表示します。見つからなければ前の表示を消します。

たとえば、`rules` の「こんにちは」の行を次のように書き換えると、たぬきの絵と一緒に「ようこそ！」と表示できます。

```js
'こんにちは': { jp: 'ようこそ！', image: './assets/img/konnichiwa.png' },
```

近い読みを探す処理や一致度の計算はサンプル側の機能です。新しいツールで「こんにちは」と完全に一致したときだけ反応させるには、最初の例の `word.textContent = text || surface;` の行を次のように変更します。

```js
word.textContent = surface === 'こんにちは' ? 'ようこそ！' : (text || surface);
```

## 開発ツールで扱えるデータと制限

[システム構成図](dev-environment.svg) のとおり、カメラ映像を使った手話認識はスマホのぽこフレが担当します。開発ツールのJavaScriptには、認識結果として `surface`、`text`、`source` の3項目だけが届きます。ぽこフレはこれらの認識結果を開発PCに送り返しません。

| 通常の手話ツール向けのコードを移すときの確認点 | 開発ツールの仕様 |
| --- | --- |
| 変換候補や認識の詳細 | 候補一覧（`candidates`）、確率、認識中のプレビュー（`preview`）、カメラ映像、骨格座標は取得できません。 |
| 学習や辞書 | 認識オプションの変更、手話の学習・登録、骨格や学習データのアップロード、個人辞書の読み書きはできません。 |
| 利用者の情報 | アカウント情報、ログイン情報、PCとの接続に使う認証情報は取得できません。 |
| 外部通信や素材 | 開発PCのAPIや外部サイト、CDNにはアクセスできません。画像やライブラリはツールのフォルダに入れ、相対パスで参照します。共通ファイルは `tools.json` の `shared` に指定します。 |

同梱サンプルに `payload.reading` や `onOverlayHidden` という記述もありますが、今回の両OSの開発ツールが渡す読みは `surface` です。画面を閉じる際の通知にも依存しないようにしてください。

## 困ったとき

| 症状 | まず確認すること |
| --- | --- |
| 一覧に新しいツールが出ない | `tools.json` のカンマ、`id` とフォルダ名、`index.html` とアイコンの場所を確認します。スマホで一覧を開き、PCで「編集後の再読み込み」を押します。 |
| PCでは表示できるが、スマホで文字が出ない | ホームでカメラを起動し、開発ツールが表示されてから手話をします。手話の後に両手を画角から下ろします。 |
| `onRecognitionResult` が動かない | 関数を `window` に登録したか、別のスクリプトで上書きしていないかを確認します。最初の例で、PCのテスト用ボタンから表示処理を切り分けられます。 |
| `AndroidOverlay` が見つからない | PCの通常のブラウザではアプリの機能を利用できません。スマホのぽこフレで「開発ツール」から開きます。 |
| `JSON.parse` でエラーになる | コールバックの引数はそのまま使います。`getApiInfo()` と `getCapabilities()` の戻り値は文字列なので解析します。 |
| 文字は出るが読み上げられない | 音量と端末の日本語読み上げ設定を確認します。Androidではオフライン用の日本語音声も必要です。 |
| 編集が反映されない | 保存先と起動中のキットが同じか確認します。サーバーを再起動した場合やPCのIPアドレスが変わった場合は、新しいQRコードで登録します。 |

接続については [README.txt](../README.txt)、開発キット全体の使い方は [README.md](../README.md) を参照してください。
