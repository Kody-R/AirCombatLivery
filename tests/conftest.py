import os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app/src/main/python'))
os.environ.setdefault('REBEL_DESKTOP_WEB',str(ROOT/'web'))
