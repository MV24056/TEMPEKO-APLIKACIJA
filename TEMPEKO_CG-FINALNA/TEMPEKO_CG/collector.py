import time
from app import fetch_zhms
try:
    while True:
        try: print('Obrađeno zapisa:',fetch_zhms(),flush=True)
        except Exception as e: print('Greška:',e,flush=True)
        time.sleep(600)
except KeyboardInterrupt:
    print('Prikupljanje zaustavljeno.')
