"""Give power_reg.kicad_pcb a purple (OSH Park) 2-layer, 2 oz, 0.8 mm stackup with white silk, ENIG.
    python3 -I generator/purple.py power_reg.kicad_pcb      (edits the file in place; run before the DRC refill)"""
import re, sys
p = sys.argv[1]
T = open(p).read()
STACK = '''		(stackup
			(layer "F.SilkS"
				(type "Top Silk Screen")
				(color "White")
			)
			(layer "F.Paste"
				(type "Top Solder Paste")
			)
			(layer "F.Mask"
				(type "Top Solder Mask")
				(color "Purple")
				(thickness 0.01)
			)
			(layer "F.Cu"
				(type "copper")
				(thickness 0.07)
			)
			(layer "dielectric 1"
				(type "core")
				(thickness 0.64)
				(material "FR4")
				(epsilon_r 4.5)
				(loss_tangent 0.02)
			)
			(layer "B.Cu"
				(type "copper")
				(thickness 0.07)
			)
			(layer "B.Mask"
				(type "Bottom Solder Mask")
				(color "Purple")
				(thickness 0.01)
			)
			(layer "B.Paste"
				(type "Bottom Solder Paste")
			)
			(layer "B.SilkS"
				(type "Bottom Silk Screen")
				(color "White")
			)
			(copper_finish "ENIG")
			(dielectric_constraints no)
		)
'''
T = re.sub(r'\t\t\(stackup\n.*?\n\t\t\)\n', '', T, flags=re.S)   # drop an old stackup, if any
assert T.count('\t(setup\n') == 1
T = T.replace('\t(setup\n', '\t(setup\n' + STACK, 1)
open(p, 'w').write(T)
print('purple stackup written')
