# audio_music_comp5: title, menu, hero_select, briefing (bars are 0-based; sources tools/audio/tracks_src/<id>.py)
Built with build_music.py through a private /tmp wrapper only because mixer.export segfaults on long single OGG writes (sent to `audio`; fix = write in 5 s chunks). Gains were solved from stem spectra (GAINS table per file), not by ear.
Verified by tool for all four: check_score "no warnings" (clash 5.2 / 2.2 / 3.1 / 5.1 %), loudness report, piano roll and spectrogram viewed, and the delivered OGG re-measured with analyze.py: no problems, 0 clipped, no silence over 1.5 s.
## title (2 layers, loop, 196.9 s)
D major, 60 -> 72 -> 76 -> 100 -> 66 -> 72 -> 54 bpm, 4/4, 60 bars, 42 chords, calm 26 parts, int 53 (27-28 at the climax). Wei in B aeolian, Shu in D ionian, Wu in A mixolydian are one pitch collection, so the motifs stack without a wrong note. Fourth theme UNITY (Wei dotted fourth + Shu sixth + Wu turn) is original.
Map: bell 0-3 (UNITY head augmented, D pedal) | wei 4-11 | shu 12-19 | wu 20-27 | conflict 28-35 | build 36-39 (stretto, general pause on beat 3 of bar 39) | union 40-47 | lift 48-55 (E major) | coda 56-59 (E falls to D, turnaround A7sus4).
Wei: 4-11, 28-31 (cell climbs B C# D E), 36, 40-47 bass, 48-55 augmented x2. Shu: 12-19, 28-35 (inverted, then D-minor lament), 37, 40-47, 48-55 inside UNITY. Wu: 20-27, 28-34 ripple, 38, 40-47 top, 48-55 diminution. UNITY whole 48-55, echo 57-59.
Development: sequence, inversion, augmentation, diminution, stretto, 3-motif counterpoint + moving bass, erhu obbligato 16-19, horn canon 48-55, D->E lift, mode mixture Dm Bb Gm (32-35), deceptive A7->Dm and A7sus4->Bm9, pedals D/A/B. Theme carried by erhu, horn, violins, trumpet, choir, trombone, tuba, cello.
Measured (OGG): calm -16.04 LUFS TP -1.51 dev 3.9 dB seam 0.27 range 10.7 dB; int -14.12 LUFS TP -1.04 dev 4.6 dB seam 0.22 range 13.1 dB.
## menu (1 layer, loop, 142.1 s)
A yu pentatonic (= C gong notes), 68 bpm with small ritardandi, 4/4, 40 bars, 21 chords, 23 parts. dawn 0-3 | theme A 4-11 (erhu, original) | answer B 12-19 (C gong colour: dizi 12-15, cello 16-19 with dizi in sixths) | develop 20-27 (canon erhu/xiao at 2 bars, lament bass A G F E D C, 16th guzheng, Bb phrygian colour at 26) | return 28-35 (theme again, phrase 2 an octave up with violins, dizi descant + cello counter-line, choir) | coda 36-39.
Peak kept low: macro <= 0.82, 1-4 kHz energy 7%, chimes/twinkle for the top octave. Measured (OGG): -14.05 LUFS TP -1.29 dev 3.4 dB seam 0.03, section range 10.1 dB.
## hero_select (1 layer, loop, 126.3 s)
G major / E minor, 92 bpm, 4/4, 48 bars, 23 chords, 30 parts. Wei E aeolian, Shu G ionian, Wu D mixolydian (one collection again). call 0-3 (horn call) | wei 4-13 (cello, horns, violins; diminished cell 12-13) | shu 14-23 (erhu, violins, dizi in sixths, harp) | wu 24-33 (D pedal, guzheng, dizi, pipa 3+3+2) | unite 34-43 (three motifs at once, gentle) | turn 44-47 (call echoed, dominant).
Motif quotes: Wei 4-11 and 34-41, Shu 14-21 and 34-41, Wu 24-31 and 34-41. Measured (OGG): -14.06 LUFS TP -1.18 dev 3.6 dB seam 0.01, range 12.6 dB.
## briefing (1 layer, loop, 99.7 s)
E phrygian, 76 bpm (push to 84 in the decision), 4/4, 32 bars, 19 chords, 25 parts. Original restless motif R (E-F second, leap, fall). drone 0-3 | council 4-11 (pipa R, tanggu/taiko gather) | debate 12-19 (erhu/dizi answer, R inverted and in sixths, cello lament; breakdown 18-19) | decision 20-27 (R in unison trombone + cello + pipa, Em over a bass climbing E F G A B C D, suona call 26-27) | settle 28-31 (F/E falls to the drone).
Measured (OGG): -14.06 LUFS TP -1.11 dev 4.5 dB seam 0.05, range 14.5 dB.
## Kept on purpose / not verified
Kept: title has no mode check (allowed_pcs unset: D->E modulation and D-minor mixture); briefing keeps the phrygian E-F rub in melody and bass (5.1% clash, below the 6% gate); title int true peak -1.04 dBTP is close to the -1.0 limit after Vorbis.
Not verified: by ear (nobody can listen), balance of leads against the bass was judged from per-part RMS only; the bass-heavy mixes follow the spectrum target curve and may sound bass-led on small speakers.
