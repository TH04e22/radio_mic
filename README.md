# 無線電麥克風音效

## 設定
### Ubuntu

開啟 linux pairwire loopback
```
pw-loopback --capture-props='media.class=Audio/Sink node.name=RadioCable node.description="Radio_Virtual_Cable"' --playback-props='media.class=Audio/Source node.name=RadioMic node.description="Radio_Virtual_Microphone" audio.channels=1 audio.position=[MONO]'
```

監聽 RadioMic 除錯用
```
pactl load-module module-loopback source=RadioCable.monitor
```

關閉
```
pactl unload-module module-loopback
```