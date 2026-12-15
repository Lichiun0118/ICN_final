# 本次驗證紀錄

驗證日期為 2026-12-15。執行環境為 Windows 11 Pro、Python 3.12.10、pygame-ce 2.5.7（SDL 2.32.10），依 README 建立 `.venv` 安裝依賴。Server 從命令列獨立啟動，成功 bind 並輸出 `UDP listening on 0.0.0.0:5000`。

## 自動化驗收

`python -m unittest discover -s tests -v` 共 32 個測試全部通過，沒有 Skip，耗時約 3.5 秒。其中 5 個為預測移動新增的測試，見下方「預測移動」。

| 範圍 | 本次結果 |
| --- | --- |
| 規則、資料驗證、記憶體傳遞的完整協定流程 | 通過。涵蓋損壞資料、冒用憑證、封包亂序、衝刺與道具、勝負、2／4／8 個 Client 物件、重連與重開。 |
| 8 人快照尺寸 | 將序號、ID、座標推近欄位上限的測試資料低於 1200 bytes。 |
| 實際 2／4／8 UDP Socket 全流程 | 通過。loopback 探測成功，`test_connection.py` 以作業系統 UDP Socket 完成完整對局。 |
| Pygame 畫面 | 通過。`test_ui.py` 以 SDL dummy 畫出所有畫面。 |

## 實際 UDP 壓測

以下結果來自 `tools.benchmark`，使用協定 v2、真實 loopback UDP Socket、一個 Server 與多個 headless Client，指令見 [TESTING.md](TESTING.md)。每組 12 秒，種子 17，`--finish` 確認各端都收到相同的 MATCH_END 排名。五組均完成，所有 Client 皆觀察到權威移動，同一 frame 的快照內容各端一致。計時使用 `time.perf_counter()`。

| 設定 | 各端平均 RTT 的平均值 | 平均 RTT 範圍 | 估計丟包率平均（範圍） | 舊快照合計 | 模擬器丟棄合計 | 控制事件重送合計 | 預測校正平均（最差） | 最大 STATE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 人，基準 | 4.6 ms | 4.6 ms | 0.0% | 0 | 0 | 0 | 0.00 px（0.00） | 287 B |
| 4 人，基準 | 4.8 ms | 4.8 ms | 0.0% | 0 | 0 | 0 | 0.00 px（0.00） | 346 B |
| 8 人，基準 | 5.0 ms | 5.0 ms | 0.0% | 0 | 0 | 0 | 0.02 px（0.09） | 439 B |
| 8 人，100 ms 單向 | 210.5 ms | 210.5 ms | 0.0% | 0 | 0 | 0 | 0.06 px（0.44） | 439 B |
| 8 人，100 ms 單向／10% 丟包／亂序 | 310.8 ms | 294.2–341.7 ms | 9.0%（5.8–15.1%） | 159 | 409 | 10 | 1.46 px（1.92） | 438 B |

數值取自每位 Client 在對局結束時（約第 12 秒）的最後一筆樣本。五組的 Server tick 皆維持 20 Hz、快照 10 Hz。8 人基準下每位 Client 累計收到約 65.9 KB（不含 UDP/IP Header），統計包含大廳與倒數階段。

- 基準組 RTT 約 4.6–5.0 ms，主要是壓測工具本身的迴圈間隔：Server 與所有 Client 在同一個迴圈輪流執行，每輪休息 4 ms，PING 與 PONG 各要等到下一輪才被處理。作業系統 loopback 本身的延遲遠小於此。
- 單純 100 ms 單向延遲的 RTT 為 206–214 ms，即設定的 200 ms 加上述迴圈間隔，符合預期。
- 受損網路的最小 RTT 為 206 ms。平均值較高，是因為亂序會額外延遲部分封包 170 ms，且遺失的 PING 不計入統計。
- 10% 丟包同時作用於傳出與接收，各端估計的快照丟包率落在 5.8–15.1%。控制事件靠 ACK 重送，10 次重送後全部送達，結算一致。

先前以 Python 3.12 的 `time.monotonic()` 計時時，Windows 上的解析度只有約 15.6 ms（`GetTickCount64()`），基準組 RTT 多數量成 0 ms、偶有 15–16 ms 的樣本，無法反映實際數值。改用 `perf_counter()` 後才量得到毫秒以下的變化。當時協定 v1 的結果：8 人基準最大 STATE 367 B；受損網路平均 RTT 322.9 ms、估計丟包率 8.8%。

逐秒樣本見 [verification-udp.csv](verification-udp.csv)，以 `player_count`、`delay_ms_each_way` 與 `configured_loss_pct_each_way` 欄位區分五組。

## 圖形實機驗收

在同一台電腦開啟 Server 與兩個圖形 Client（Alice、Bob），連線 `127.0.0.1:5000`。依序確認以下流程，與 Server 紀錄相符：

1. 兩位玩家加入大廳，Ready 後由房主開局，經過三秒倒數進入對局。
2. 對局約 70 秒後一位玩家關閉視窗，Server 記錄為主動離開並淘汰，剩餘玩家獲勝，進入結算。
3. 房主按 Return to Lobby 後回到大廳。

跨電腦 LAN、Client 逾時後重連、macOS 和 Linux 仍需實機驗證。

## 先前的記憶體傳輸測量

在無法使用 loopback 的環境中，曾以 8 個真實 Client 程式物件、同一套 JSON 解析與 Server 規則，在同一行程內以 10 ms 虛擬時鐘步進傳遞 bytes。數據截取於開始收集後第 11 秒，RTT 包含虛擬時鐘排程。

| 設定 | 各端平均 RTT 的平均值 | 各端快照估計丟包率的平均值 | 八端舊快照合計 | 最大 STATE |
| --- | ---: | ---: | ---: | ---: |
| 基準 | 10.0 ms | 0.0% | 0 | 361 B |
| 100 ms 單向／10% 丟包／額外亂序 | 321.9 ms | 11.2% | 138 | 367 B |

逐秒樣本見 [verification-simulated.csv](verification-simulated.csv)。受損組的平均 RTT 與本次實際 UDP 結果（322.9 ms）一致。

## 預測移動（協定 v2）

自己的角色改用 Client-side Prediction，設計見 [ARCHITECTURE.md](ARCHITECTURE.md)。傷害、道具、淘汰及結果仍由 Server 判定。

- `test_prediction.py` 以同一組按鍵、兩次衝刺與撞牆路線逐 tick 比對，125 個 tick 的預測位置與 Server 位置誤差都在 10⁻⁶ px 以內。
- `test_network.py` 在 100 ms 單向延遲、10% 丟包與亂序下讓 Client 換四個方向移動，停止輸入後預測位置與 Server 權威位置相差小於 1.5 px（快照座標取整）。
- 8 人實際 loopback UDP 壓測的校正距離見上方「實際 UDP 壓測」的「預測校正」欄。校正距離是每收到一個快照，預測位置被修正的距離，取各 Client 最近 50 次的平均。

基準與單純延遲下預測幾乎不需校正。剩下的校正來自遺失或亂序的 INPUT：Server 以新按鍵補上缺號，若玩家剛好在遺失的那幾步換了方向，就會和 Client 的紀錄不同。以預設速度 200 px/s 計算，一個 tick 移動 10 px，平均校正約為其七分之一，並在 0.1 秒內淡出。

試玩時曾發現角色偶爾跳動。當時 Server 每個 tick 只採用最新收到的 INPUT，延遲造成 INPUT 成批抵達時，有的被跳過、有的被重複使用，於是每隔一陣子就要修正一整個 tick（10–14 px）。改為一筆 INPUT 走一步、並以 `perf_counter()` 計時後，以獨立的 Server 程序實測：100 ms 延遲下的校正從偶發 10–14 px 降為 0，10% 丟包下平均 0.12 px；無延遲時每畫格移動距離的標準差從 1.03 px 降為 0.51 px，畫面更平順。STATE 因新增 `ack` 欄位，最大值由 367 B 增為 439 B；欄位推至上限的 8 人快照仍低於 1200 bytes。
