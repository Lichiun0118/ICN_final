# Last Zone

**Last Zone** 是計算機網路期末專案。2～8 位玩家透過 UDP 加入同一台伺服器，在持續移動與縮小的安全區內生存。Pygame Client 負責輸入、繪圖和顯示網路統計。Server 負責位置、碰撞、道具、血量與排名。

## 安裝

需要 **Python 3.11 以上**。圖形 Client 使用 Pygame Community Edition，匯入名稱是 `pygame`。Server、協定測試和壓測工具只使用 Python 標準函式庫。

在解壓縮後的 `LastZone` 資料夾開啟終端機。Windows PowerShell 可用以下指令建立虛擬環境。

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

若目前終端機已啟用虛擬環境，也可以執行 `pip install -r requirements.txt`。macOS 和 Linux 的虛擬環境直譯器位於 `.venv/bin/python`。

### 打包成 exe（不用安裝 Python）

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -m tools.build_exe            # exe + 獨立的 assets 資料夾
.\.venv\Scripts\python.exe -m tools.build_exe --single   # 全部包進單一 exe
```

預設產生 `dist\LastZone\` 資料夾：

```text
LastZone\
├─ LastZone.exe   遊戲本體與 Python 執行環境（約 15 MB）
├─ assets\        字體與授權等資源，可直接替換，不必重新打包
└─ README.txt     給玩家的簡短說明
```

把整個資料夾（或壓縮檔）給同學即可，`assets` 要和 exe 放在一起；少了它遊戲仍可執行，但會改用系統字體。若想只傳一個檔案，用 `--single` 產生把資源包在裡面的 `dist\LastZone.exe`（約 18 MB）。設定與重連資料存在 `%LOCALAPPDATA%\LastZone`。第一次開房時 Windows 防火牆會詢問 `LastZone.exe`，請允許私人網路。GitHub Actions 每次也會打包資料夾版，在該次執行頁面的 **LastZone-windows** artifact 下載。

發布新版：推送版本 tag，`.github/workflows/release.yml` 會在 GitHub 上跑測試、打包資料夾版並自我測試，再建立 Release 並附上 `LastZone-<版本>-windows.zip`：

```powershell
git tag v1.0.0
git push origin v1.0.0
```

`LastZone.exe --self-test`（或 `python -m client.main --self-test`）會確認字體載入、自動開房、加入、送出一則聊天並等 Server 回傳，成功時結束碼為 0（找不到字體為 2），用來確認打包結果可用。

介面字體是隨遊戲附上的 [jf open 粉圓](https://github.com/justfont/open-huninn-font)（SIL OFL 1.1，授權見 `assets/fonts/jf-openhuninn-LICENSE.txt`），每台電腦顯示都相同，打包的 exe 也已內含。

## 啟動一場遊戲

### 在遊戲裡開房間（不必另開 Server）

```text
python -m client.main --name Alice
```

1. 開房的人在主選單選 **Host Game**，填名稱和 UDP 埠（預設 `5000`），按 **Create Room**。Server 在遊戲內的背景執行緒啟動，自己自動加入並成為 Host。
2. 大廳右上角顯示 **Room address**，例如 `192.168.1.23:5000`。其他人選 **Join Game** 填這個位址；同一台電腦上的其他視窗填 `127.0.0.1`。
3. Windows 防火牆第一次詢問時，允許 Python 使用私人網路。
4. 開房者按 **Disconnect** 或關閉遊戲時房間會解散，其他玩家收到 Server 關閉的通知。

Host Game 頁右側可切換房間規則：人數上限（2–8）、對局時間（1:00／1:30／2:30／5:00）、移動速度（150／200／250）與毒圈傷害（5／10／15／25 HP/s）。

### 設定

主選單的 **Settings** 可調整以下項目，會儲存在本機（Windows 為 `%LOCALAPPDATA%\LastZone\settings.json`），連同上次填的名稱、位址、埠號在下次開遊戲時自動帶入。命令列的 `--name`、`--host`、`--port`、`--test-mode` 會蓋過儲存的值。

| 分類 | 項目 |
| --- | --- |
| 一般 | 語言（English／繁體中文）、網路統計面板（對局中也可按 F3） |
| 畫面 | 全螢幕（隨時可按 F11）、畫面更新上限 60／120／144 FPS、畫質（低／中／高，預設高：以視窗實際解析度繪製，文字與圓形最清楚） |
| 網路技術 | 預測移動開／關、其他玩家插值延遲（自動或固定 50／100／160 ms），下次連線時套用，可用來在課堂上對照有無這些技術的差別 |
| 網路模擬 | 測試模式、單向延遲、丟包率、封包亂序 |

### 另開獨立 Server

也可以讓 Server 單獨執行（例如課堂 Demo、壓測或不想讓某位玩家當主機時）。打開一個終端機啟動 Server，再打開兩個終端機各啟動一個 Client。以下指令假設 `python` 已指向安裝依賴的環境。

```text
python -m server.main
python -m client.main --name Alice
python -m client.main --name Bob
```

Windows 也能使用 `run_server.bat`、`run_client.bat`。若專案內有 `.venv`，啟動腳本會自動選用裡面的 Python，也可以在腳本後面加上同樣的參數。

1. 兩個視窗都選 **Join Game**。在同一台電腦時，Server Address 填 `127.0.0.1`，Port 填 `5000`，名稱各自不同。
2. 按 **Connect**。成功加入後，第一位連上的玩家是 Host。
3. 每位玩家按 **Ready**，Host 按 **Start Game**。倒數三秒後開局。
4. **WASD** 移動，移動時按 **Shift** 衝刺。衝刺撞到其他玩家會把對方撞飛約 110 px，可以把人推出圈外。留在圓內以免扣血；最後一個階段（預設最後 10 秒）安全區會縮到消失，撐到最後 HP 最高的人獲勝。補血包回復 25 HP，黃色道具提升速度 5 秒，藍色道具為反彈護盾（6 秒內被撞飛時改把撞人者推飛並消耗），紫色道具為稀有的全場網路干擾（對其他所有存活玩家造成 4 秒週期性卡頓）。
5. **F3** 開關網路統計：右側列出數字，場地左上角畫出最近 30 秒的 RTT、快照遺失率與插值延遲曲線。淘汰後能繼續看全場，按 **Q / E** 切換標記的存活玩家。
6. 看完排名後，Host 按 **Return to Lobby**，所有在線玩家會返回大廳並重新準備。

一般回合為 150 秒。最後一名存活者獲勝。時間到時依序比較 HP 及與最終圓心的距離，兩者相同則並列。全員同一個 tick 淘汰時顯示無人生還的平局。

## 同區網與斷線

- Server 預設監聽所有 IPv4 介面 `0.0.0.0:5000`。同一區網的同學可在用戶端輸入主機的區域網路 IPv4 位址，例如由 Windows 的 `ipconfig` 查出。`0.0.0.0` 是監聽位址，用戶端應填實際位址。
- Windows 防火牆如有提示，允許 Python 經私人網路接收連線。若需手動設定入站規則，使用 **UDP** 及 Server 的埠號。使用自訂埠時，Server 與 Client 的埠號要相符。
- 跨網際網路可能需要路由器 UDP Port Forwarding 或其他網路設定。校園 Wi-Fi 的用戶端隔離、雙層 NAT 或 CGNAT 都可能讓傳輸無法直接抵達。
- 按 **Disconnect** 會嘗試通知伺服器並釋出名額。連線中斷時，伺服器預設 4 秒後標記離線，再保留 20 秒。原視窗可按 **Reconnect**。若 Client 突然關閉，重開後使用相同名稱、位址與埠號，程式會嘗試用本機暫存的 Token 恢復該局。對局在這段時間仍持續。
- 大廳、對局與結算畫面都可以按 **Enter** 聊天，再按 Enter 送出、Esc 取消。對局中打字時角色會停下；訊息在場地左下角顯示 10 秒。
- Server 以 **Ctrl+C** 停止，並嘗試通知在線的 Client。客戶端也會透過收包逾時偵測異常中斷。

## 課堂 Demo

```powershell
python -m server.main --host 0.0.0.0 --port 5000 --duration 45 --speed 200 --zone-damage 15 --max-players 8
python -m client.main --name Alice --csv measurements/alice-base.csv
python -m client.main --name Bob --test-mode --delay 100 --loss 10 --reorder --csv measurements/bob-impaired.csv
```

`--duration` 等比例調整所有縮圈階段。亦可在主選單的 **Settings** 開啟 **Test mode**，切換延遲、丟包和亂序，連線時套用。延遲設定是**單向**延遲，100 ms 雙向套用後，RTT 通常增加約 200 ms。

## 測試與文件

```text
python -m unittest discover -s tests -v
python -m tools.benchmark --players 8 --seconds 12 --delay 100 --loss 10 --reorder --finish --csv measurements/8p-impaired.csv
```

- [系統架構與 UDP Packet Flow](docs/ARCHITECTURE.md)
- [JSON 封包格式、驗證規則與範例](docs/PROTOCOL.md)
- [測試、CSV 欄位與 8～10 分鐘展示流程](docs/TESTING.md)
- [本次執行結果與驗證範圍](docs/VERIFICATION.md)

每次 push 與 Pull Request 會由 GitHub Actions 在 Ubuntu 和 Windows 上自動執行上述測試與一次 UDP 壓測，設定見 [.github/workflows/tests.yml](.github/workflows/tests.yml)。

主要可調設定在 [shared/config.py](shared/config.py)。其他玩家以每秒 20 次的快照做畫面插值，晚多少依實測網路抖動自動調整（區網約 55–70 ms，網路差時拉長），自己的角色使用 Client-side Prediction 立即移動，再以 Server 快照校正，細節見架構文件。
