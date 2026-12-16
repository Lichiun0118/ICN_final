# Last Zone UDP 協定 v3

每個 IPv4 UDP datagram 是一個 UTF-8 JSON object。上限 1200 bytes，以標準 MTU 1500 的 IPv4/IPv6 網路為設計目標。JSON 採緊湊編碼。Server 對每個在線 Client 個別送快照。所有欄位都必填，允許空值的欄位明列。Schema 按方向實作於 `shared/protocol.py`。未知訊息、未知欄位、重複鍵、不合法 UTF-8、錯誤版本、型別不符與超長資料均直接捨棄。

## 基本欄位

| 類型 | 驗證規則 |
| --- | --- |
| Header | `v` 為整數 3。v2 新增 `MATCH_START.speed` 與 `STATE.ack`，供 Client 預測移動；v3 新增 `INPUT.hist` 輸入冗餘。各版本互不相容。`t` 為區分大小寫的訊息名稱。 |
| Sequence | 非負整數，最大 `2^53−1`。用於 `epoch`、`seq`、`rev`、`sync`、`ping`、`tick`、`frame`、`dash` 及道具 ID。JSON `true` 和 `false` 只可用在 Boolean 欄位。 |
| Identifier | `eid`、`ack`、`token` 和非空的 `reply`、`resume` 為 24 個小寫十六進位字元。 |
| Player ID | `1..2^31−1`。暫無在線房主時 `host` 為 `null`。 |
| Name | 1～16 個可列印 Unicode 字元，UTF-8 不超過 48 bytes，無前後空白。房內名稱不分大小寫唯一。 |
| Time | 整數毫秒，範圍 0～3,600,000。 |
| Position | 整數像素。預設 `x=0..1000`、`y=0..700`。 |
| Zone | `[x,y,r]`，半徑為正整數，預設上限 350。Stage 從 0 起算，預設 0～5。 |
| Auth | `id` 和 `token` 都必須吻合傳送端點的工作階段。 |
| Stats rate | 整數十分之一 Hz，範圍 0～1000。例如 200 代表 20 Hz。 |

## 訊息表

| 訊息 | 方向 | 驗證與用途 |
| --- | --- | --- |
| `HELLO` | C → S | `eid, name, resume`。新連線的 `resume` 是 `null`，重連填原 Token。 |
| `WELCOME` | S → C | `eid, reply, id, token, input_seq, dash, ready_rev`。`reply` 對應 HELLO 的 `eid`。序號用於續接輸入與 Ready。 |
| `READY` | C → S | Auth、`eid, epoch, rev, ready`。`ready` 為 Boolean。同大廳採最大 `rev`。 |
| `LOBBY_STATE` | S → C | `sync, epoch, phase, count, max, host, players`。`phase` 0=大廳、1=倒數、2=對局、3=結算。`count` 是剩餘倒數 ms。`max` 2～8。`players` 最多 8 列，每列 `[id,name,color,ready,connected]`，`color` 0～7，末兩欄為 Boolean。 |
| `START_REQUEST` | C → S | Auth、`eid, epoch`。驗證大廳、房主、至少 2 人且所有成員在線並 Ready。 |
| `MATCH_START` | S → C | `eid, epoch, duration, speed`。`duration` 為總回合毫秒。`speed` 為本局基本移動速度（px/s），1～1400 的整數或小數，Client 預測移動時使用。 |
| `INPUT` | C → S | Auth、`epoch, seq, keys, dash, hist`。`hist` 最多 3 列，依序是 `seq-1`、`seq-2`、`seq-3` 當時送出的 `[keys,dash]`，讓遺失的 INPUT 能由下一筆原樣補回。`keys` 0～31，位元 W=1、S=2、A=4、D=8、Shift=16。`dash` 是 Shift 按下次數的累計序號。Client 每個 tick（預設 20 Hz）送一筆，`seq` 每筆加一。Server 把每筆當作一個 tick 的移動依序套用。 |
| `STATE` | S → C | `epoch, tick, frame, time, left, zone, stage, next, p, ack, i, rates`。`time, left, next` 依序為回合已經過、回合剩餘、階段剩餘的毫秒。`p` 最多 8 列，每列 `[id,x,y,hp,stamina,flags]`。`ack` 最多 8 列，每列 `[id,seq]`，是 Server 最後套用到該玩家移動的 INPUT `seq`，本局尚未套用時為 0。HP、體力預設 0～100。`flags` 0～7，位元 1=存活、2=在線、4=加速中。`i` 最多 6 列，每列 `[item_id,kind,x,y]`，`kind` 0=補血、1=加速。`rates` 為 `[tick_hz×10,snapshot_hz×10]`。 |
| `ZONE_UPDATE` | S → C | `eid, epoch, stage, target, end`。`target` 是該階段的終點圓，`end` 是相對於開局的終點毫秒。Client 以 `STATE` 畫當前圓。 |
| `PLAYER_ELIMINATED` | S → C | `eid, epoch, player, cause`。原因為 `zone`、`left` 或 `timeout`。 |
| `MATCH_END` | S → C | `eid, epoch, winners, ranks`。最多 8 個勝者 ID 和 8 列排名。每列 `[id,rank,survived_ms,hp]`，`rank` 預設 1～8。 |
| `PING` | C → S | Auth、`ping`。 |
| `PONG` | S → C | 回覆同一個 `ping`。 |
| `HEARTBEAT` | C → S | Auth。伺服器以收到的合法封包更新最近活躍時間。 |
| `ACK` | 雙向 | 雙方均帶 `ack`，Client 回 ACK 時另帶 Auth。 |
| `LEAVE` | C → S | Auth、`eid`。Server 提前 ACK，釋出名額，短時間記憶已離開的端點以回覆重送。 |
| `ERROR` | S → C | `reply, message`。`reply` 可為 `null`。`message` 為 1～120 個可列印 ASCII 字元。 |
| `RETURN_LOBBY` | C → S | Auth、`eid, epoch`。目前房主可在結算階段讓所有人回到大廳。 |
| `SHUTDOWN` | S → C | `eid`。Server 關閉前盡力多送幾次。 |

## 重送、回復與順序

HELLO、READY、START_REQUEST、RETURN_LOBBY、LEAVE 和伺服器的 WELCOME、MATCH_START、ZONE_UPDATE、PLAYER_ELIMINATED、MATCH_END 使用事件重送。預設 250 ms 重送一次，最多保留 6.5 秒。接收端記憶已處理的事件約 19.5 秒。HELLO 收到 ACK 後仍等 WELCOME，以便取回登入憑證。用原 Event ID 重送 HELLO 不會新增角色。INPUT、STATE、LOBBY_STATE 與 PING/PONG 憑下一個新封包回復。一般 ACK 與 ERROR 為盡力送達。

`epoch` 過期的資料不套用。同一個對局內，Client 使用 `tick` 驗證快照順序，`frame` 計算遺失與亂序。LOBBY_STATE 用全伺服器單調增加的 `sync`。可以容忍控制事件和狀態快照互相先到。不同玩家可能收到不同的可靠事件 ID；結果內容和快照對所有人一致。

## JSON 範例

以下每一行代表一個 datagram。JOIN ACK 和有憑證的 ACK 均有示例。

```jsonl
{"v":3,"t":"HELLO","eid":"aaaaaaaaaaaaaaaaaaaaaaaa","name":"Alice","resume":null}
{"v":3,"t":"WELCOME","eid":"bbbbbbbbbbbbbbbbbbbbbbbb","reply":"aaaaaaaaaaaaaaaaaaaaaaaa","id":1,"token":"111111111111111111111111","input_seq":0,"dash":0,"ready_rev":0}
{"v":3,"t":"READY","id":1,"token":"111111111111111111111111","eid":"cccccccccccccccccccccccc","epoch":0,"rev":1,"ready":true}
{"v":3,"t":"LOBBY_STATE","sync":7,"epoch":0,"phase":0,"count":0,"max":8,"host":1,"players":[[1,"Alice",0,true,true],[2,"Bob",1,true,true]]}
{"v":3,"t":"START_REQUEST","id":1,"token":"111111111111111111111111","eid":"dddddddddddddddddddddddd","epoch":0}
{"v":3,"t":"MATCH_START","eid":"eeeeeeeeeeeeeeeeeeeeeeee","epoch":2,"duration":150000,"speed":200.0}
{"v":3,"t":"INPUT","id":1,"token":"111111111111111111111111","epoch":2,"seq":21,"keys":9,"dash":0,"hist":[[9,0],[8,0],[8,0]]}
{"v":3,"t":"STATE","epoch":2,"tick":40,"frame":21,"time":2000,"left":148000,"zone":[500,350,300],"stage":0,"next":18000,"p":[[1,606,291,100,100,3],[2,294,347,100,100,3]],"ack":[[1,38],[2,37]],"i":[[1,0,600,410]],"rates":[200,200]}
{"v":3,"t":"ZONE_UPDATE","eid":"ffffffffffffffffffffffff","epoch":2,"stage":1,"target":[480,380,230],"end":50000}
{"v":3,"t":"PLAYER_ELIMINATED","eid":"0123456789abcdef01234567","epoch":2,"player":2,"cause":"zone"}
{"v":3,"t":"MATCH_END","eid":"123456789abcdef012345678","epoch":3,"winners":[1],"ranks":[[1,1,51200,83],[2,2,51200,0]]}
{"v":3,"t":"PING","id":1,"token":"111111111111111111111111","ping":14}
{"v":3,"t":"PONG","ping":14}
{"v":3,"t":"HEARTBEAT","id":1,"token":"111111111111111111111111"}
{"v":3,"t":"ACK","ack":"aaaaaaaaaaaaaaaaaaaaaaaa"}
{"v":3,"t":"ACK","id":1,"token":"111111111111111111111111","ack":"bbbbbbbbbbbbbbbbbbbbbbbb"}
{"v":3,"t":"LEAVE","id":2,"token":"222222222222222222222222","eid":"23456789abcdef0123456789"}
{"v":3,"t":"ERROR","reply":"dddddddddddddddddddddddd","message":"All players must be connected and ready."}
{"v":3,"t":"RETURN_LOBBY","id":1,"token":"111111111111111111111111","eid":"3456789abcdef0123456789a","epoch":3}
{"v":3,"t":"SHUTDOWN","eid":"456789abcdef0123456789ab"}
```
