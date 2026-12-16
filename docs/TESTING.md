# 測試與課堂展示

## 自動化測試

```text
python -m unittest discover -s tests -v
```

| 測試 | 預期結果 |
| --- | --- |
| `test_protocol.py` | 驗證欄位、範圍、UTF-8、來源方向、超長和重複鍵，確認 8 人快照在 1200 bytes 以下。 |
| `test_rules.py`、`test_items_and_dash.py` | 驗證碰撞、斜向正規化、縮圈、扣血、勝負、道具、衝刺與 Ready 權限。 |
| `test_network.py` | 用記憶體傳遞真正的 JSON datagram，以固定種子驗證 Join/ACK、10% 丟包、100 ms 單向延遲、亂序、多人狀態、重開、重連與清除逾時名額。 |
| `test_connection.py` | 使用作業系統 UDP Socket，跑 2、4、8 個 Client 的完整對局。先測試本機能否接收 UDP；受限制時會顯示 Skip。 |
| `test_prediction.py` | 逐 tick 比對預測與 Server 的移動、碰撞、衝刺與撞退（雙方在 3 tick 延遲下重播結果與 Server 一致），驗證重播未確認輸入、平滑校正與大幅校正時直接對齊。`test_network.py` 另在 100 ms 延遲、10% 丟包與亂序下確認預測停止後與權威位置一致。 |
| `test_chat.py` | 聊天依編號交付：缺號時暫存後面的訊息、補上後依序顯示、逾期才跳過；文字規則；3 個 Client 在 100 ms 延遲、10% 丟包與亂序下看到完全相同的對話順序；洗版被頻率限制擋下；後加入者不會等加入前的訊息。 |
| `test_history.py` | F3 曲線的資料：遺失率只算最近 2 秒（整局累計值會掩蓋變化），只保留 30 秒樣本，未開局時不記插值延遲。 |
| `test_assets.py` | 資源搜尋順序：exe 旁的 `assets` 資料夾優先，其次是單檔 exe 內含與原始碼目錄；資料夾缺的檔案會往下一處找。 |
| `test_host.py` | 在背景執行緒開房，兩個 UDP Client 加入大廳；停止後確認 Client 收到關機通知且埠號釋出，並確認埠號被占用時開房失敗。另跑一次 `--self-test` 流程，並確認它不會動到使用者的設定路徑。 |
| `test_settings.py` | 設定檔的讀寫、錯誤值回到預設、預設值循環，以及中文翻譯與 `{參數}` 是否與英文一致。 |
| `test_ui.py` | 安裝 Pygame 後用 SDL dummy 以英文和中文畫各個畫面，並確認 Settings 的切換會儲存、開房規則會套用。額外使用可見視窗人工驗收操作手感、排版與選單。 |

### 可重跑的實際網路實驗

下列指令使用真實 loopback UDP。這些 headless Client 與圖形遊戲共用同一個 Client 網路程式。工具建立獨立的測試房間、確認每人 ID、輸入權威移動、比較同一 frame 的資料，`--finish` 另確認各端的排名。工具設定圈外傷害為零，以便持續收集樣本並固定在時間上限比較；正式遊戲採用預設傷害。

```text
python -m tools.benchmark --players 2 --seconds 12 --finish --csv measurements/2p.csv
python -m tools.benchmark --players 4 --seconds 12 --finish --csv measurements/4p.csv
python -m tools.benchmark --players 8 --seconds 12 --finish --csv measurements/8p.csv
python -m tools.benchmark --players 8 --seconds 12 --delay 100 --finish --csv measurements/8p-delay.csv
python -m tools.benchmark --players 8 --seconds 12 --delay 100 --loss 10 --reorder --finish --csv measurements/8p-impaired.csv
```

`--snapshot-rate`（5、10、20 Hz）可覆寫快照頻率；插值延遲預設自動調整，加上 `--interp-delay`（ms）則改為固定值，用來比較其他玩家的顯示延遲，例如：

```text
python -m tools.benchmark --players 8 --seconds 12 --delay 100 --loss 10 --reorder --finish --snapshot-rate 10 --interp-delay 160 --csv measurements/old.csv
python -m tools.benchmark --players 8 --seconds 12 --delay 100 --loss 10 --reorder --finish --snapshot-rate 20 --interp-delay 100 --csv measurements/new.csv
```

可用同樣的 `--seed` 比較不同設定。網路模擬在 Client 的傳出與接收路徑各執行一次，非阻塞佇列控制送達時間。亂序模式額外延遲部分封包 170 ms，使後發的封包有機會先到。預設模擬環境為關閉。

### CSV 欄位與解讀

| 欄位 | 意義與限制 |
| --- | --- |
| `seconds, player, phase` | 每位 Client 的採樣時間、名稱、階段。命令列工具另外記錄 `player_count`。 |
| `delay_ms_each_way, configured_loss_pct_each_way, reorder` | 測試參數。單向 100 ms 預期往返增加約 200 ms，另受排程和亂序影響。 |
| `sent_packets, received_packets, received_bytes` | 成功提交 OS Socket 的傳出筆數，以及通過模擬後應用程式收到的封包和 bytes。Bytes 不含 UDP/IP Header。 |
| `rtt_ms, average_rtt_ms, min_rtt_ms, max_rtt_ms` | 依收到 PONG 的 PING 樣本計算，最多保留 120 筆。逾時或遺失的 PING 不進入統計。 |
| `estimated_loss_pct` | 當局首個收到的 STATE 到目前最大 `frame` 間，`100 × (預期數 − 唯一收到數) / 預期數`。最近 256 frame 內的遲到封包可以修正缺口。未涵蓋首包前、最後封包後、其他訊息，亦可能暫時計入尚未到達的快照。 |
| `out_of_order_packets` | 收到比最新 STATE 更舊或同序號的筆數。這些快照不覆寫畫面。 |
| `server_tick_hz, snapshot_hz, max_state_bytes` | Server 的近期執行頻率與 Client 看到最大的 STATE JSON 封包。 |
| `snapshot_rate, interp_adaptive, interp_delay_ms` | 壓測使用的快照頻率、插值延遲是否自動調整，以及實際插值延遲的平均。 |
| `display_lag_ms, others_error_px` | 壓測工具以 60 FPS 取樣：其他玩家在畫面上比 Server 落後的時間，以及與 Server 實際位置的平均距離。遊戲本身的 CSV 不含這兩欄。 |
| `starved_pct` | 插值斷糧比例：要顯示的時間點已超過最新快照的畫格比例，這些畫格其他玩家會停住。F3 的 `Interp` 一列顯示為 hold。 |
| `prediction_error_px` | 自己角色最近 50 次快照校正的平均距離（px）。越小代表預測越準，淘汰後或尚未開始預測時為空白。 |
| `simulator_drops, control_retries` | 壓測工具額外記錄模擬器丟棄數和 Client 可靠事件重送數。含兩個方向的模擬丟棄，與 STATE 的估計丟包率定義不同。 |

可將基準與受損網路的 CSV 按 Client 分組，畫 RTT 隨時間、最大 STATE bytes 和範圍內的估計丟包率。實際已跑的結果見 [VERIFICATION.md](VERIFICATION.md)。

### GitHub Actions

`.github/workflows/tests.yml` 在每次 push、Pull Request 或手動觸發時執行。矩陣為 Ubuntu 與 Windows、Python 3.11 與 3.13，各自安裝 `requirements.txt`、跑完整測試，再以 8 人、100 ms 延遲、10% 丟包與亂序跑一次 6 秒的實際 UDP 壓測。Pygame 以 SDL dummy 驅動執行，不需要螢幕。壓測 CSV 會上傳為 Actions artifact，可在該次執行的頁面下載。

測試全部通過後，`Windows exe` 工作以 `requirements-build.txt` 的固定版 PyInstaller 打包資料夾版（`LastZone.exe` 與 `assets`），再實際執行 `LastZone.exe --self-test`（確認內建字體載入、開房、透過真正的 UDP 加入並完成金鑰交換、送出聊天並收到 Server 回傳），結束碼為 0 才上傳 **LastZone-windows** artifact。

## 實機驗收

1. 同機開 Server 與至少兩個圖形 Client，確認地址欄、房主限制與倒數。另用 **Host Game** 開房，確認大廳顯示房間位址、其他視窗可加入，以及開房者離開後其他人收到關機通知。
2. 操作 WASD，在另一個視窗查看位置。按 Shift 確認體力消耗與回復。移到圈外扣血，再進圈確認傷害停止。
3. 讓至少一人淘汰。檢查觀戰、全部客戶端的排名及回大廳重開。三人以上較容易展示觀戰。
4. 以同區網的兩台機器重做。防火牆若阻擋，確認 Server 的入站 UDP 埠和兩台機器的 IPv4。
5. 測試正常退出、模擬暫時中斷、重連與等待保留期滿。暫時中斷情境可用測試套件自動重現，或以 LAN Client 暫時失去本地連線的方式驗收。
6. 用延遲、丟包、亂序兩種設定對照 Debug Overlay，再匯出 CSV。關閉 Server，觀察收到關機通知或連線逾時的處理。

## 8～10 分鐘展示

| 時間 | 操作 |
| --- | --- |
| 0:00–1:30 | 啟動 Server、兩或三個 Client，示範 UDP Join、房主與 Ready。 |
| 1:30–4:00 | 開啟 45 秒對局，依序展示同步位置、平滑縮圈、扣血、衝刺、淘汰或結算。 |
| 4:00–6:30 | 開 F3，比較正常 Client 和模擬 100 ms、10% 丟包、亂序的另一個 Client。曲線圖上可直接看到網路變差時 RTT 跳升、快照遺失出現，插值延遲在數秒內自動拉長。 |
| 6:30–8:30 | 展示可靠事件重送、Socket 壓測結果與 CSV 欄位。 |
| 8:30–10:00 | 現場改一項參數，重開 Server 或使用新參數重跑對局。 |

| 現場修改 | 位置 |
| --- | --- |
| 快速縮圈或改變移動速度 | `--duration 45 --speed 230`，或 `shared/config.py` 的 `ZONE_STAGES` / `MOVE_SPEED` |
| 圈外傷害、最大玩家數 | `--zone-damage 15 --max-players 4` |
| 100 ms 延遲、10% 丟包、亂序 | Client Settings 預設，或 `--test-mode --delay 100 --loss 10 --reorder` |
| 看 JSON 驗證與重送 | `shared/protocol.py`、`network/reliability.py`、`server/main.py --debug` 提供拒收紀錄 |
| 比較快照速率或插值 | `shared/config.py` 的 `TICK_RATE`、`SNAPSHOT_RATE`、`INTERPOLATION_DELAY`、`INTERP_ADAPTIVE`，或壓測的 `--snapshot-rate`、`--interp-delay` |
