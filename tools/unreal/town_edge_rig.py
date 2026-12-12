"""Prints the TownEdge light rig's console line (town_edge_tables.rig_command) for the capture scripts: `python town_edge_rig.py [key=number ...]`."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import town_edge_tables as T  # noqa: E402

if __name__ == "__main__":
    print(T.rig_command({k: float(v) for k, v in (a.split("=") for a in sys.argv[1:])}))
