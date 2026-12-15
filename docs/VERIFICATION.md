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

下表為協定 v1（加入預測移動之前）的結果。v2 的結果見下方「預測移動」。以下結果來自 `tools.benchmark`，使用真實 loopback UDP Socket、一個 Server 與多個 headless Client，指令見 [TESTING.md](TESTING.md)。每組 12 秒，種子 17，`--finish` 確認各端都收到相同的 MATCH_END 排名。四組均完成，所有 Client 皆觀察到權威移動，同一 frame 的快照內容各端一致。

| 設定 | 各端平均 RTT 的平均值 | 平均 RTT 範圍 | 估計丟包率平均（範圍） | 舊快照合計 | 模擬器丟棄合計 | 控制事件重送合計 | 最大 STATE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 人，基準 | 0.0 ms | 0.0 ms | 0.0% | 0 | 0 | 0 | 263 B |
| 4 人，基準 | 0.9 ms | 0.9 ms | 0.0% | 0 | 0 | 0 | 306 B |
| 8 人，基準 | 0.8 ms | 0.8 ms | 0.0% | 0 | 0 | 0 | 367 B |
| 8 人，100 ms 單向／10% 丟包／亂序 | 322.9 ms | 267.9–369.2 ms | 8.8%（3.4–14.3%） | 172 | 421 | 12 | 366 B |

數值取自每位 Client 在對局結束時（約第 12 秒）的最後一筆樣本。四組的 Server tick 皆維持 20 Hz、快照 10 Hz。8 人基準下每位 Client 累計收到約 57.7 KB（不含 UDP/IP Header），統計包含大廳與倒數階段。

- 受損網路的最小 RTT 為 218 ms，符合單向 100 ms 套用於雙向後約增加 200 ms 的預期。平均值較高，是因為亂序會額外延遲部分封包 170 ms，且遺失的 PING 不計入統計。
- 10% 丟包同時作用於傳出與接收，各端估計的快照丟包率落在 3.4–14.3%。控制事件靠 ACK 重送，12 次重送後全部送達，結算一致。
- 基準組 RTT 接近 0 ms。Python 3.12 在 Windows 上的 `time.monotonic()` 使用 `GetTickCount64()`，解析度約 15.6 ms，因此 loopback RTT 多數量測為 0，偶有 15–16 ms 的樣本。需要更細的本機 RTT 時，可改用 Python 3.13 以上，或改以 `time.perf_counter()` 計時。

逐秒樣本見 [verification-udp.csv](verification-udp.csv)，以 `player_count` 與 `delay_ms_each_way` 欄位區分四組。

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
- 8 人實際 loopback UDP 壓測（12 秒、種子 17）結果如下。校正距離是每收到一個快照，預測位置被修正的距離，取各 Client 最近 50 次的平均。

| 設定 | 各端平均校正 | 最差的 Client | 最大 STATE |
| --- | ---: | ---: | ---: |
| 8 人，基準 | 0.02 px | 0.16 px | 439 B |
| 8 人，100 ms 單向 | 0.06 px | 0.44 px | 439 B |
| 8 人，100 ms 單向／10% 丟包／亂序 | 1.40 px | 2.54 px | 429 B |

基準與單純延遲下預測幾乎不需校正。剩下的校正來自遺失或亂序的 INPUT：Server 以新按鍵補上缺號，若玩家剛好在遺失的那幾步換了方向，就會和 Client 的紀錄不同。以預設速度 200 px/s 計算，一個 tick 移動 10 px，平均校正約為其七分之一，並在 0.1 秒內淡出。

試玩時曾發現角色偶爾跳動。當時 Server 每個 tick 只採用最新收到的 INPUT，延遲造成 INPUT 成批抵達時，有的被跳過、有的被重複使用，於是每隔一陣子就要修正一整個 tick（10–14 px）。改為一筆 INPUT 走一步、並以 `perf_counter()` 計時後，以獨立的 Server 程序實測：100 ms 延遲下的校正從偶發 10–14 px 降為 0，10% 丟包下平均 0.12 px；無延遲時每畫格移動距離的標準差從 1.03 px 降為 0.51 px，畫面更平順。STATE 因新增 `ack` 欄位，最大值由 367 B 增為 439 B；欄位推至上限的 8 人快照仍低於 1200 bytes。
