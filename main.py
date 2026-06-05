import pyaudio
import numpy as np
from scipy import signal
import time
from pynput import keyboard

# 音訊參數設定
CHUNK = 1024
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 44100

p = pyaudio.PyAudio()

# 尋找實體麥克風與虛擬線路的索引
mic_device = {
    "id": None,
    "name": None,
}

cable_device = {
    "id": None,
    "name": None,
}

for i in range(p.get_device_count()):
    dev = p.get_device_info_by_index(i)
    name = dev['name']

    if "Default Source" in name and mic_device["id"] is None:
        mic_device["id"] = i
        mic_device["name"] = dev["name"]

    if "RadioCable" == name:
        cable_device["id"] = i
        cable_device["name"] = dev["name"]

print(f"使用實體麥克風 ID: {mic_device['id']}, 名稱: {mic_device['name']}")

device_info = p.get_device_info_by_index(mic_device["id"])
actual_channels = device_info.get('maxInputChannels', 1)

print(f"正在開啟裝置 {mic_device['name']}，系統支援聲道數: {actual_channels}")

print(f"使用虛擬線路 ID: {cable_device['id']}, 名稱: {cable_device['name']}")

# 砍掉高低音，製造對講機乾癟感
sos = signal.butter(10, [200, 2000], 'bp', fs=RATE, output='sos')

# 生成無線電開啟時的音訊資料
def generate_start_beep():
    duration = 0.2 # 嗶一聲長度
    f1, f2 = 800, 1250 # 嗶嗶聲的頻率
    t = np.linspace(0, duration, int(RATE * duration), False)
    beep1 = np.sin(f1 * t * 2 * np.pi)
    beep2 = np.sin(f2 * t * 2 * np.pi)
    # 組合兩段頻率並轉為 16-bit PCM
    beep = np.concatenate([beep1, beep2]) * 8000 
    return beep.astype(np.int16).tobytes()

# 生成 Roger Beep 的音訊資料
def generate_roger_beep():
    duration = 0.5 # 嗶一聲長度
    f =  1250 # 嗶嗶聲的頻率
    t = np.linspace(0, duration, int(RATE * duration), False)
    beep = np.sin(f * t * 2 * np.pi)

    # 組合兩段頻率並轉為 16-bit PCM
    beep = np.concatenate([beep]) * 8000 
    return beep.astype(np.int16).tobytes()

START_BEEP_DATA = generate_start_beep()
ROGER_BEEP_DATA = generate_roger_beep()

# 輸入流: 讀取真實麥克風
input_stream = p.open(format=FORMAT, channels=CHANNELS, rate=RATE,
                      input=True, input_device_index=mic_device["id"],
                      frames_per_buffer=CHUNK)

# 輸出流：寫入虛擬麥克風 (CABLE Input)
output_stream = p.open(format=FORMAT, channels=2, rate=RATE,
                       output=True, output_device_index=cable_device["id"],
                       frames_per_buffer=CHUNK)



print(">>> 提示：按住 [空白鍵] 開始對講，放開時會觸發 Roger Beep。\n")

is_pressed = False
def on_press(key):
    print("[degug]")
    global is_pressed
    if key == keyboard.Key.space:
        if not is_pressed:
            is_pressed = True
            print("[無線電] 按下空白鍵，開始發話...")

def on_release(key):
    global is_pressed
    if key == keyboard.Key.space:
        is_pressed = False
        print("[無線電] 放開空白鍵，發送 Roger Beep...")

        # 這裡觸發你原本「播放嗶嗶聲」的邏輯
        print("[無線電] 發話結束，發送 Roger Beep...")
        output_stream.write(ROGER_BEEP_DATA)
        time.sleep(0.3) # 稍微緩衝


# 啟動非阻塞式的鍵盤監聽器
# listener = keyboard.Listener(on_press=on_press, on_release=on_release)
# listener.start()

try:
    output_stream.write(START_BEEP_DATA)
    while True:
        
        # 1. 讀取實體麥克風
        data = input_stream.read(CHUNK, exception_on_overflow=False)
        audio_data = np.frombuffer(data, dtype=np.int16)
        
        # 2. 數位訊號start處理：加上無線電濾波
        filtered_audio = signal.sosfilt(sos, audio_data)
        
        # 3. 加上微弱的持續沙沙聲 (白噪音)
        noise = np.random.normal(0, 150, CHUNK) # 150 為雜音強度
        radio_voice = filtered_audio + noise

        # 先把音訊正規化到 -1.0 到 1.0 之間
        normalized_voice = radio_voice / 32768.0

        drive = 4.5 # 驅動強度（數字越大，聲音越沙啞越悶）
        # 使用 np.tanh 進行軟切片
        saturated_voice = np.tanh(normalized_voice * drive)

        # 3. 把數值還原回 16-bit PCM 範圍
        radio_voice = (saturated_voice * 30000).astype(np.int16)       

        # 4. 防止爆音溢位，並轉回 bytes 輸出給虛擬麥克風
        #radio_voice = np.clip(radio_voice, -32768, 32767).astype(np.int16)

        # 將單聲道複製並堆疊成雙聲道
        # np.repeat(..., 2) 會把 [A, B, C] 變成 [A, A, B, B, C, C] 
        # 這在音訊格式裡代表：左耳A、右耳A、左耳B、右耳B...
        stereo_radio_voice = np.repeat(radio_voice, 2)
        output_stream.write(stereo_radio_voice.tobytes())
            

except KeyboardInterrupt:
    
    print("\n程式關閉中...")
    print("[無線電] 發話結束，發送 Roger Beep...")
    output_stream.write(ROGER_BEEP_DATA)
    time.sleep(0.3) # 稍微緩衝
    input_stream.stop_stream()
    input_stream.close()
    output_stream.stop_stream()
    output_stream.close()
    # listener.stop()
    p.terminate()
