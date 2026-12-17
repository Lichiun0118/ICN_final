# 系統架構

```mermaid
flowchart TD
    UI["Pygame 與玩家輸入"] --> Client["UDP Client"]
    Client <-->|"JSON datagrams"| Server["UDP Server"]
    Server -->|"驗證與分派"| Lobby["大廳與工作階段"]
    Lobby --> Rules["對局規則"]
    Rules -->|"位置、安全區、道具、排名"| Server
    Client -->|"快照與統計"| UI
```

| 層級 | 主要檔案 | 職責 |
| --- | --- | --- |
| 連線 | `server/udp_server.py`、`client/udp_client.py` | IPv4 UDP、非阻塞收發、JSON 驗證、來源端點、加入與 Session Token |
| Server | `server/session.py`、`server/player_manager.py`、`server/lobby_manager.py` | 房主交接、Ready、倒數、工作階段、固定 Tick、快照與事件 |
| 規則 | `server/game_manager.py`、`server/zone_manager.py`、`server/item_manager.py` | 位移、衝刺、道具、危險區扣血、淘汰與排名 |
| Client | `client/game_client.py`、`client/interpolation.py`、`client/game.py`、`client/renderer.py`、`client/ui/` | 送完整按鍵狀態、接收結果、插值、觀戰、畫面與 CSV |
| 通用 | `shared/config.py`、`shared/protocol.py`、`shared/models.py`、`shared/geometry.py` | 設定、雙向 Schema、資料模型、幾何與碰撞 |
| 測試 | `network/`、`tools/benchmark.py`、`tests/` | ACK 重送、延遲、快照遺失估計、測試模式和測試工具 |

### UDP Packet Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HELLO with Event ID
    S-->>C: ACK
    S-->>C: WELCOME with ID and token
    C->>S: ACK for WELCOME
    loop Lobby
        S-->>C: LOBBY_STATE
        C->>S: READY or START_REQUEST
        S-->>C: ACK
    end
    S-->>C: MATCH_START
    C->>S: ACK
    loop Match
        C->>S: INPUT and HEARTBEAT
        S-->>C: STATE
        C->>S: PING
        S-->>C: PONG
    end
    S-->>C: MATCH_END
    C->>S: ACK
```

伺服器對每個在線端點個別執行 `sendto`。固定 20 Hz 推進物理，每個 tick 都送出快照（20 Hz）。每輪處理有限數量的入站封包，積欠時分批補跑 Tick。畫面迴圈獨立以 60 FPS 為目標。遊戲使用單一伺服器事件迴圈來序列化多玩家輸入，跨作業系統的實際速率可在 F3 查看。

Client 每個 tick 送一次當下完整的按鍵 bitmask，與 Server 的 20 Hz 一致。Server 只接受該局較新的 `seq`，每筆 INPUT 排入佇列，代表一個 tick 的移動。每個 Server tick 平均處理一筆，網路抖動造成成批抵達時最多一次補上 4 筆（`INPUT_BURST`），佇列超過 8 筆捨棄最舊的（`INPUT_QUEUE`），因此 Client 無法藉多送封包加速。每筆 INPUT 也附上前 3 筆的按鍵與衝刺序號（`hist`，`INPUT_REDUNDANCY`），`seq` 中間有缺號時 Server 用這些原始資料補回遺失的步數；更早的缺號才以新收到的按鍵猜測補上（`INPUT_GAP_FILL`）。沒有收到 INPUT 時角色不移動。若某位玩家的 INPUT 曾經剛好錯過一個 tick（這個 tick 沒東西可走、下個 tick 補兩步），Server 之後會替他在佇列多留一步備用（`INPUT_RESERVE_MAX`），讓晚到的 INPUT 不再造成停頓；備用步連續 10 秒沒用到就拿掉（`INPUT_RESERVE_DECAY`）。計時穩定的玩家不受影響，不穩的玩家在別人畫面上晚 50 ms，換得平順。Shift 按下時遞增 `dash` 序號，後續 INPUT 接著帶最新值，讓一次封包遺失後仍能收到衝刺要求。斜向除以向量長度，碰撞按 X、Y 分軸解析以便沿牆滑動。小步進可避免衝刺直接穿越障礙物。

Server 切換階段時圓心固定於地圖正中央，僅依階段縮小半徑。伺服器對半徑隨時間插值，使用未取整的座標判定扣血。快照以像素整數傳給所有人。Client 使用最近快照向後渲染一段時間再做線性插值，這段延遲會自動調整：每收到一個快照，記下「它抵達前，畫面至少要落後多少才不會用完手上的快照」，涵蓋快照間隔、抖動與中間遺失的快照；取最近 3 秒（60 個）的第 90 百分位加 5 ms 為目標，限制在 50–300 ms（`INTERP_*`）。延遲上升時以每秒 0.25 秒快速追上，下降時以每秒 0.03 秒緩慢降低，避免其他玩家看起來忽快忽慢。開局前以 100 ms（`INTERPOLATION_DELAY`）起算，`INTERP_ADAPTIVE = False` 時固定使用此值。快照不足時沿用最近資料，F3 的 `Interp` 一列顯示目前延遲與這種畫格的比例。快照頻率與插值延遲的取捨見 [VERIFICATION.md](VERIFICATION.md)。不同 Client 可能短暫顯示不同時間點，但採用同一權威資料。

### 自己角色的預測移動

其他玩家照上述方式插值，自己的角色則用 Client-side Prediction，按下按鍵的同一個 tick 就在畫面上移動，不必等 Server 往返。

- 移動、碰撞、衝刺與體力回復集中在 `shared/movement.py`，Server 與 Client 執行同一段程式。速度由 `MATCH_START.speed` 提供。
- Client 每個 tick 送出一筆 INPUT，同時用同一組按鍵推進預測位置，並把 `(seq, keys, dash)` 存進歷史（`client/prediction.py`）。
- Server 也是一筆 INPUT 走一步，所以只要 INPUT 沒有遺失，Server 套用完第 N 筆後的位置，與 Client 預測的第 N 步完全相同，網路抖動不會造成誤差。
- STATE 的 `ack` 告訴 Client Server 已套用到哪一筆 INPUT。Client 從快照中自己的權威位置、體力、衝刺剩餘時間與撞退狀態重新開始，重播 `seq` 較新的輸入，得到新的預測位置。
- 新舊預測的差距不直接跳過去，而是記成畫面偏移，以 0.1 秒時間常數逐漸淡出（`PREDICTION_SMOOTHING`）。差距超過 80 px（`PREDICTION_SNAP`）時直接對齊。畫面在兩個預測 tick 之間做線性插值，使 60 FPS 下移動平順。
- 加速道具與淘汰只由 Server 判定。Client 依快照的加速旗標調整預測速度，淘汰後停止預測並進入觀戰。F3 的 `Prediction` 一列顯示最近 50 次校正的平均距離。
- Client 與 Server 的主迴圈以 `time.perf_counter()` 計時。Python 3.13 以前，Windows 上的 `time.monotonic()` 每 15.6 ms 才更新一次，在 60 FPS 下會讓部分畫格停住。

### 房間與工作階段

- 狀態依序為 `Lobby → Countdown → Playing → Results → Lobby`。每次切換增加 `epoch`。大廳倒數有玩家離開或逾時會取消，回到 Lobby 重設 Ready。
- `ID + session key 的 HMAC + UDP 來源端點` 一起比對（見下方「金鑰交換與封包簽章」）。HELLO 恢復要求以 Token 的雜湊代號與持有證明更新端點。保留期間並未暫停對局，斷線者不能操作，但仍可能遭圈外傷害。重連可恢復同一 ID，包含已被淘汰的狀態。
- 房主以目前最早加入且在線的玩家為準。主動退出立即移出工作階段，在局內會遭淘汰。逾時後保留名額至重連期限，然後釋出。原始比賽名單保留到結算完成，便於顯示退出和逾時玩家的排名。
- 控制事件用 Event ID 辨識。收件方重複 ACK，但只執行一次。ACK 證明封包收件，不代表指令符合房主與 Ready 等規則。Server 定期廣播房間狀態，Client 可用較高 `epoch` 恢復當前階段。房主要求重開後，Server 等在線端點確認結算或重送期滿，才送出新大廳。
- Client 工作階段暫存於本機使用者設定目錄，供相同加入資料重開時使用。新端點需要等舊端點離線，才能取回相同玩家。正常退出會移除本機權杖。
- 伺服器會丟棄過長、格式不符、簽章不符或未授權的封包。每個端點的令牌桶限制傳送頻率。

### 金鑰交換與封包簽章（`shared/crypto.py`）

只用 Python 標準函式庫（`hashlib`、`hmac`、`secrets`）：

1. **Diffie-Hellman 金鑰交換。** HELLO 帶 Client 的 DH 公開值，WELCOME 帶 Server 的（RFC 3526 group 14，2048 bit，私密指數 256 bit）。雙方各自算出同一把 session key，金鑰本身從不上網路。Server 會拒絕 `0、1、p-1` 等退化公開值。
2. **Token 加密傳送。** WELCOME 裡的 Token 以 session key 衍生的一次性金鑰 XOR 加密（`seal`）。之後所有封包都不再帶 Token。
3. **封包簽章。** WELCOME 之後，Client 每個封包都帶 `mac`：以 session key 對其餘欄位（依鍵排序的緊湊 JSON）計算 HMAC-SHA256，截成 128 bit。Server 用常數時間比對；被改過任何欄位或不知道金鑰的封包一律丟棄。
4. **重連不洩漏 Token。** 恢復要求送 Token 的 SHA-256 代號（`resume`）與以 Token 為金鑰、對本次 DH 公開值算的 HMAC（`proof`）。證明綁定這次握手，在網路上重播舊的 HELLO 無法換到新的 session key。

效果：只能**監聽**網路的人（例如同一 Wi-Fi 下抓包）拿不到 Token 或金鑰，因此無法冒充玩家、偽造輸入或把別人踢出房間；`tests/test_network.py` 驗證偽造與竄改的 INPUT 都會被忽略。限制：DH 沒有身分驗證，能在握手時**攔截並改寫**封包的中間人仍可分別與雙方建立金鑰；Server 送往 Client 的封包（STATE 等）未簽章，資料也未加密。完整防護需要預先分享的金鑰或憑證，超出課堂 LAN 遊戲的需求。

### 玩家互動：衝刺撞退

衝刺中的玩家碰到別人（兩圓距離 ≤ 2×半徑＋4 px），對方會沿兩人連線方向被推開 0.2 秒、共 110 px（`KNOCK_SPEED` 550 px/s × `KNOCK_DURATION`），撞人的一方衝刺立即結束，被撞的一方若正在衝刺也一併取消。撞退可以把人推出安全區，最後一圈會縮到半徑 0，所以結局一定比 HP。

撞退本身由 Server 判定，但位移寫在共用的 `advance_body`（每一步先照按鍵移動，再套用剩餘的撞退速度，同樣會沿障礙物滑動）。STATE 的 `ack` 列帶上撞退速度與剩餘時間，被撞的玩家收到後從那一刻的權威狀態重播自己未確認的輸入，結果與 Server 完全一致（`test_prediction.py` 在 3 tick 延遲下逐步比對）。從被撞到 Client 得知，中間這段時間無法預先知道，所以畫面會出現一次校正；撞退距離超過 80 px 時直接對齊，看起來就是被撞飛。其他玩家畫面上，被撞者外圍會出現紅圈（flags 位元 8）。若被撞者持有反彈護盾（flags 位元 32，持續 6 秒），撞擊時會消耗效果並改將撞人者反彈推飛；此外場上亦會依權重生成稀有的全場網路干擾道具（kind 3），撿取後會對其他存活玩家施加 4 秒的週期性凍結（flags 位元 16），期間內 Server 暫停推進該玩家位置且不更新 applied_seq，模擬封包未送達的卡頓體感。

### F3 即時曲線圖（`network/history.py`、`client/ui/graphs.py`）

Client 每 0.25 秒記一筆樣本，保留 30 秒：最新的 RTT、快照遺失率、目前的插值延遲。遺失率取最近 2 秒內「應收到的快照數」與「實際收到數」的差，而不是整局累計值，否則網路變差時曲線幾乎不會動。每張圖的縱軸上限取 1、2、5 乘以 10 的次方中，足以容納 30 秒內最大值的最小者，並有下限，避免小雜訊被放大。

### 聊天（`client/chat.py`）

聊天在 UDP 上同時需要「可靠」與「照順序」：

1. Client 以可靠事件送出 `CHAT`，沿用 Event ID、ACK 與重送。
2. Server 檢查文字（長度、可列印字元，schema 層把關）與發言頻率（每位玩家一個令牌桶：`CHAT_BURST` 3 則，之後每 `CHAT_INTERVAL` 1.5 秒補 1 則），通過後給一個全房間遞增的編號 `n`，再以可靠事件轉發給所有在線玩家，包含發言者本人。
3. `ChatLog` 依 `n` 交付。重送的訊息可能晚於後面的訊息抵達，這時後面的訊息先暫存，等缺號補上才一起顯示；缺號超過重送期限（`CHAT_GAP_WAIT` = 6.5 秒）代表 Server 已放棄，才跳過。
4. WELCOME 帶 `chat`（目前最後的編號），新加入或重連的玩家從下一則開始，不會為了加入前的訊息空等。

因為所有人都以 Server 指定的順序顯示，連發言者自己的訊息也等 Server 轉發回來才出現，每個人看到的對話順序一致。按 Enter 開始輸入時，移動鍵與衝刺會暫停，避免打字時角色亂跑。

### 遊戲內開房（Host Game）

- `client/host.py` 的 `HostedServer` 在遊戲行程內建立同一個 `GameServer`，綁定 `0.0.0.0:埠號`，由背景執行緒以和 `server.main` 相同的迴圈呼叫 `step()`。Server 程式碼完全沿用，沒有第二套規則。
- 開房者的 Client 仍經由 `127.0.0.1` 的真實 UDP 與 Server 往來，和其他玩家一樣受 Server 權威、預測與校正約束，不會因為同一行程而直接讀寫遊戲狀態。
- Server 每秒 20 tick，計算量小；pygame 繪圖時多半釋放 GIL，Windows 拖動視窗時主執行緒停住，背景執行緒仍持續運作。8 人、60 FPS 實測開房者 RTT 約 15 ms，與另開 Server 行程的約 17 ms 相當，兩者都主要是畫格間隔。
- 大廳顯示的房間位址取自作業系統選路結果：對外部位址 `connect()` 一個 UDP Socket 再讀 `getsockname()`，不會真的送出封包。多張網卡時可能需要改用 `ipconfig` 查到的位址。
- 開房者離開或關閉遊戲時，Server 在自己的執行緒內關閉並廣播 `SHUTDOWN`。房間不做主機轉移。埠號被占用時顯示錯誤，綁定失敗的 Socket 會立即關閉。
- 新開的房間不可能認得上一間房的 Token，因此開房時會略過本機暫存的恢復權杖。

### 設定與語言

- `client/settings.py` 定義各設定的預設值與可循環的選項，存成使用者目錄下的 JSON（環境變數 `LASTZONE_SETTINGS` 可改路徑，測試即用此方式避免動到真實設定）。讀取時逐項驗證，格式不符的項目回到預設值；寫入先寫暫存檔再取代，避免半寫入。
- 預測移動與插值延遲在建立 `GameClient` 時傳入，關閉預測時自己的角色改用快照插值顯示；開房規則轉成 `Rules` 交給 `HostedServer`。
- 畫面以 1320×820 的版面座標排版。畫質「中」先畫在這個大小再平滑縮放到視窗；「低」改用不平滑的縮放並關閉反鋸齒；「高」直接以視窗的縮放倍率（1–2 倍）建立畫布與地圖、字型也依倍率放大，最後不需再縮放，文字與圓形最清楚。繪圖都經過 `Pen` 把版面座標乘上倍率，點擊判定仍用版面座標。1920×1080 視窗下每格繪製約 5.8 ms（低）、8.1 ms（中）、5.4 ms（高，省去縮放）。
- `client/i18n.py` 以英文原文為鍵查中文。同一英文需要兩種譯法時以 `|` 附加情境（如 `Ready|status`）。Server 的錯誤訊息在線上維持英文，由 Client 顯示時翻譯，協定不受語言影響。中文粗體使用字型本身的粗體檔，而非程式模擬加粗。
- 介面字體為 `assets/fonts/jf-openhuninn-2.1.ttf`（jf open 粉圓，SIL OFL 1.1），中英文共用同一套。它只有一種粗細，標題以字級區分而不做合成粗體。資源由 `client/assets.py` 依序尋找：exe 旁的 `assets` 資料夾（預設的資料夾版打包）、單檔 exe 解開的 `sys._MEIPASS`、原始碼目錄；都找不到時退回系統的微軟正黑體與 Bahnschrift。

### 原始目錄

```text
LastZone/
├── server/            UDP、玩家名單、大廳和對局規則
├── client/            UDP Client、Pygame、介面、插值和遊戲內開房
│   └── ui/
├── shared/            設定、資料模型、幾何和協定
├── network/           重送、RTT、統計與封包模擬
├── tools/             實際 UDP 壓測與 CSV
├── tests/             單元、協定、畫面和實際 Socket 測試
├── docs/
├── README.md
├── requirements.txt
├── run_server.bat
└── run_client.bat
```
