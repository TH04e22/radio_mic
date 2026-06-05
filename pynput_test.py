from pynput import keyboard

def on_press(key):
    print("有按鍵被按下了")

def on_release(key):
    print("有按鍵被放開了")


with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
    listener.join()
    
