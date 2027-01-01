# Optical PatternKey 1.0.12 preview
Optional dependencies: pip install -r requirements-optical.txt (in addition to base requirements).
`python optical.py embed credential.hpk artwork-key.png --artwork artwork.png`
`python optical.py scan artwork-key.png recovered.hpk`
Use recovered.hpk with existing PatternKey tools and the original password.
The visible QR-H carrier includes HDK1: followed by URL-safe base64 of the existing 80-byte HPK1 credential and an 8-byte SHA-256 checksum. QR error correction and finder patterns are provided by standard QR technology, not a new HaruDots optical standard. The checksum is not authentication; password-based AES-GCM authentication remains required. Keep credentials private: copies can be attacked offline. The artwork marker has a white quiet zone and is placed bottom-right. No invisible embedding, physical camera validation or live capture. Multiple detected distinct valid credentials are rejected; detection is not guaranteed to find every marker. No original file is overwritten.
Three targeted tests passed on synthetic images; full historical suite not rerun.
