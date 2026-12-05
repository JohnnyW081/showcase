import sys, subprocess, time, urllib.parse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
subprocess.run('agent-browser set viewport 1440 1000 2', shell=True, capture_output=True)
for name, u in [('_s1', 'http://127.0.0.1:8131/a/1.html')]:
    subprocess.run(['agent-browser', 'open', u], shell=True, capture_output=True)
    time.sleep(3)
    subprocess.run(['agent-browser', 'screenshot', f'D:/Agent/showcase/{name}.png'], shell=True, capture_output=True)
    print('shot', name)
