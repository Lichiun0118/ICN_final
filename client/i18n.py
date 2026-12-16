"""Interface language. Text is written in English and looked up here for Chinese.

A key may carry a context after "|" ("Ready|status") when one English word needs two
translations; English shows the part before it. Server messages stay English on the
wire and are translated on display, so the protocol does not depend on the language.
"""

LANGUAGE_NAMES = {"en": "English", "zh": "繁體中文"}
language = "en"

ZH = {
    # Main menu and settings
    "Online survival arena": "線上生存競技場",
    "Join Game": "加入遊戲",
    "Host Game": "開房間",
    "Settings": "設定",
    "Quit Game": "離開遊戲",
    "‹  Main Menu": "‹  主選單",
    "ON": "開",
    "OFF": "關",
    "Auto": "自動",
    "General": "一般",
    "Language  {value}": "語言  {value}",
    "Debug overlay  {value}": "網路統計面板  {value}",
    "F3 toggles network statistics during a match.": "對局中也可按 F3 開關網路統計。",
    "Display": "畫面",
    "Fullscreen  {value}": "全螢幕  {value}",
    "Frame rate cap  {value} FPS": "畫面更新上限  {value} FPS",
    "F11 toggles fullscreen at any time.": "隨時可按 F11 切換全螢幕。",
    "Graphics quality  {value}": "畫質  {value}",
    "Low": "低",
    "Medium": "中",
    "High": "高",
    "High draws at your screen's resolution; Low is the lightest.": "高畫質以螢幕實際解析度繪製；低畫質最省效能。",
    "Network techniques": "網路技術",
    "Client-side prediction  {value}": "預測移動  {value}",
    "Interpolation delay  {value}": "其他玩家插值延遲  {value}",
    "Prediction moves your character at once; off waits for the server.":
        "預測讓自己的角色立即移動；關閉後要等伺服器回應才會動。",
    "Auto follows measured jitter; fixed values are for comparison.":
        "自動會依實測抖動調整；固定值用來對照比較。",
    "These apply from the next connection.": "以上設定在下次連線時套用。",
    "Network simulation": "網路模擬",
    "Test mode  {value}": "測試模式  {value}",
    "One-way delay  {value} ms": "單向延遲  {value} ms",
    "Packet loss  {value}%": "丟包率  {value}%",
    "Reordering  {value}": "封包亂序  {value}",
    "Click a setting to cycle its presets. Settings are saved on this computer.":
        "點擊設定可切換預設值。設定會儲存在這台電腦。",
    # Host and join
    "PLAYER NAME": "玩家名稱",
    "UDP PORT": "UDP 埠",
    "SERVER ADDRESS": "伺服器位址",
    "Starting…": "啟動中…",
    "Create Room": "建立房間",
    "Connecting…": "連線中…",
    "Connect": "連線",
    "Room rules": "房間規則",
    "Max players  {value}": "人數上限  {value}",
    "Match length  {value}": "對局時間  {value}",
    "Move speed  {value}": "移動速度  {value}",
    "Zone damage  {value} HP/s": "毒圈傷害  {value} HP/s",
    "Rules apply to rooms you host. Click to cycle.": "規則套用於你開的房間，點擊可切換。",
    "The room runs inside this game, so no separate server is needed.":
        "房間在遊戲內執行，不需要另外開伺服器。",
    "Friends on the same network join with this computer's address,":
        "同一網路的朋友用這台電腦的位址加入，",
    "shown in the lobby. Allow Python through Windows Firewall if asked.":
        "位址會顯示在大廳。Windows 防火牆詢問時請允許 Python。",
    "Leaving the lobby closes the room for everyone.": "開房者離開時，房間會對所有人關閉。",
    "Simulation on   ·   {delay} ms   ·   {loss}% loss": "網路模擬開啟   ·   {delay} ms   ·   丟包 {loss}%",
    "Use 127.0.0.1 when running both on this computer.": "伺服器在同一台電腦時填 127.0.0.1。",
    # Lobby
    "Lobby": "大廳",
    "{count} / {capacity} connected": "{count} / {capacity} 已連線",
    "Room address  {address}": "房間位址  {address}",
    "PLAYER": "玩家",
    "STATUS": "狀態",
    "YOU": "你",
    "HOST": "房主",
    "Reconnecting…": "重新連線中…",
    "Ready|status": "已準備",
    "Not ready": "未準備",
    "Ready": "準備",
    "Unready": "取消準備",
    "Start Game": "開始遊戲",
    "Disconnect": "離開",
    "Starting in {count}": "{count} 秒後開始",
    "Everyone must be ready to start.": "所有人準備好才能開始。",
    # Results
    "Match Results": "對局結果",
    "Waiting for the server’s result…": "等待伺服器結果…",
    "Winner  ·  {names}": "勝利  ·  {names}",
    "Draw  ·  {names}": "平手  ·  {names}",
    "Draw  ·  No survivors": "平手  ·  無人生還",
    "RANK": "名次",
    "SURVIVAL TIME": "存活時間",
    "Return to Lobby": "返回大廳",
    "Waiting for the host to reopen the lobby.": "等待房主重新開啟大廳。",
    # Match HUD
    "{time} remaining": "剩餘 {time}",
    "PLAYERS ALIVE": "存活玩家",
    "Health   {hp} HP": "生命   {hp} HP",
    "Stamina   {value}%": "體力   {value}%",
    "SPECTATING": "觀戰中",
    "Arena view": "全場視角",
    "Q / E   Cycle survivors": "Q / E   切換存活者",
    "Zone stage {stage}  ·  {time}": "毒圈階段 {stage}  ·  {time}",
    "Sent / received   {sent} / {received}": "送出 / 接收   {sent} / {received}",
    "RTT avg/min/max   {summary}": "RTT 平均/最低/最高   {summary}",
    "Estimated loss   {value}%": "估計丟包   {value}%",
    "Old frames   {value}": "過時快照   {value}",
    "Interp   {delay} ms · hold {hold}%": "插值   {delay} ms · 停頓 {hold}%",
    "Tick / snapshot   {tick} / {snapshot} Hz": "Tick / 快照   {tick} / {snapshot} Hz",
    "Max STATE   {value} B": "最大 STATE   {value} B",
    "Retries   {value}": "重送   {value}",
    "Prediction   {value}": "預測校正   {value}",
    "off": "關閉",
    "eliminated": "遭淘汰",
    "left the match": "離開對局",
    "timed out": "連線逾時",
    "WASD   Move     ·     Shift   Dash     ·     Enter   Chat     ·     F3   Network stats":
        "WASD   移動     ·     Shift   衝刺     ·     Enter   聊天     ·     F3   網路統計",
    "Synchronizing with the server…": "與伺服器同步中…",
    "Connection Interrupted": "連線中斷",
    "Reconnect": "重新連線",
    "Main Menu": "主選單",
    "Disconnecting…": "離開中…",
    # Messages from the client
    "Enter a printable player name up to {max} characters.": "請輸入最多 {max} 個字元的玩家名稱。",
    "Enter a valid UDP port between 1 and 65535.": "請輸入 1 到 65535 之間的 UDP 埠。",
    "UDP port {port} is already in use. Try another port.": "UDP 埠 {port} 已被占用，請換一個。",
    "Enter a server IPv4 address or hostname and a valid UDP port.":
        "請輸入伺服器的 IPv4 位址或主機名稱，以及有效的 UDP 埠。",
    "Could not open a UDP connection. Check the server address.": "無法建立 UDP 連線，請檢查伺服器位址。",
    "The server shut down.": "伺服器已關閉。",
    "Connection timed out. Check the server IP and UDP port.": "連線逾時，請檢查伺服器 IP 與 UDP 埠。",
    "Server connection lost.": "與伺服器的連線中斷。",
    # Messages from the server
    "This UDP endpoint already has a player.": "這個 UDP 端點已經有玩家。",
    "The UDP endpoint already has a player.": "這個 UDP 端點已經有玩家。",
    "Room is full.": "房間已滿。",
    "That player name is already in use.": "這個玩家名稱已被使用。",
    "A match is in progress. Wait for the next lobby.": "對局進行中，請等待下一場。",
    "Reconnect window expired or session was closed.": "重新連線期限已過，或工作階段已關閉。",
    "Waiting for the previous UDP endpoint to time out.": "等待先前的 UDP 端點逾時。",
    "Only the host can start the match.": "只有房主能開始對局。",
    "At least two players are required.": "至少需要兩位玩家。",
    "All players must be connected and ready.": "所有玩家都必須在線並準備好。",
    "Configured obstacles block all starting positions.": "障礙物擋住了所有出生點。",
    "CHAT": "聊天",
    "Last {seconds} s": "最近 {seconds} 秒",
    "Snapshot loss": "快照遺失",
    "Interpolation delay": "插值延遲",
    "Press Enter to chat": "按 Enter 聊天",
    "Enter   Send     ·     Esc   Cancel": "Enter   送出     ·     Esc   取消",
    "You are sending messages too fast.": "訊息送太快了，請稍等。",
}


def tr(text, **values):
    """Translate text to the current language, then fill in {values}."""
    if language == "zh":
        text = ZH.get(text, text)
    text = text.split("|", 1)[0]
    return text.format(**values) if values else text


def on_off(flag):
    return tr("ON" if flag else "OFF")
