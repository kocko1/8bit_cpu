"""Phase 4b: import the Freerouting session (.ses) into the board, refill planes, save.

  "%LOCALAPPDATA%/Programs/KiCad/10.0/bin/python.exe" scripts/import_route.py output/route/8bit_computer.ses
"""
import os
import sys
import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, '8bit_computer.kicad_pcb')

ses = sys.argv[1]
board = pcbnew.LoadBoard(PCB)
for t in list(board.GetTracks()):      # replace any previous routing
    board.Remove(t)
ok = pcbnew.ImportSpecctraSES(board, ses)
print('import ok:', ok)
tracks = [t for t in board.GetTracks() if t.GetClass() == 'PCB_TRACK']
vias = [t for t in board.GetTracks() if t.GetClass() == 'PCB_VIA']
print('tracks:', len(tracks), 'vias:', len(vias))
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)
