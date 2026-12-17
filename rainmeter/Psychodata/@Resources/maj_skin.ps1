# Met a jour les stats du skin Psychodata depuis la memoire, puis rafraichit.
import sys
import os
sys.path.insert(0, os.path.expanduser("~\\fiches-revision"))
import memoire

memoire.exporter_rainmeter()
memoire.rafraichir_rainmeter()
