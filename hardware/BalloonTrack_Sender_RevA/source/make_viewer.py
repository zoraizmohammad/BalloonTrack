from pathlib import Path
import json,base64
R=Path(__file__).resolve().parents[1]
data=(R/'source/assembly.json').read_text()
manifest=(R/'docs/part_manifest.json').read_text()
template=R/'source/viewer_template.html'
html=template.read_text().replace('__MODEL_DATA__',data).replace('__PART_MANIFEST__',manifest)
(R/'BalloonTrack_Sender_Assembly_Viewer.html').write_text(html)
print('viewer',len(html))
