import sys, subprocess, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
subprocess.run('agent-browser set viewport 390 844 2', shell=True, capture_output=True)
subprocess.run(['agent-browser', 'open', 'http://127.0.0.1:8131/a/1.html'], shell=True, capture_output=True)
time.sleep(3)
subprocess.run(['agent-browser', 'screenshot', 'D:/Agent/showcase/_m1.png'], shell=True, capture_output=True)
print('ok')
