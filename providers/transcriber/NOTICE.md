# Notice: what the transcriber image installs or fetches for the `prosody` verb

The `prosody` verb measures how a recording was spoken (pitch, loudness, rate). It uses the programs below, which the image installs or fetches at build.
The workbench distributes none of them: none is in this repository, and the image is built on the person's computer by `whispercpp.py build --confirmed` and is
never published. The image carries this file at `/usr/share/doc/openhora/NOTICE.md` and the pin at `/opt/openhora/wheel-pin.json`. The licences were read on
2026-12-14 from each wheel's own metadata and its `.dist-info`. The verb never sends anything off the computer: it runs in a container with no network.

## The libraries under the LGPL, and what they bundle

Libsndfile and libsoxr, and the libquadmath of the scipy x86_64 wheel, are used unmodified, as shared libraries inside the wheels they come in, and the wheels are unpacked as they are. Nothing of them is changed, relinked or
compiled by the workbench. The person who builds the image holds the wheels' files (the pin names each by size and sha256) and may replace any of them: the
libraries are separate files in the image's Python site folder, so the LGPL's right to relink is kept.

| Library | Version | Where it is | Licence | Source |
|---------|---------|-------------|---------|--------|
| libsndfile | 1.2.2 (read from `soundfile.__libsndfile_version__`) | inside the wheel `soundfile` 0.14.0, as `_soundfile_data/libsndfile_<arch>.so`; the wheel's `_soundfile_data/COPYING` is the LGPL-2.1 text (sha256 `ad01ea5cd2755f6048383c8d54c88459cd6fcb17757c5c8892f8c5ea060f6140`) | LGPL-2.1 | https://github.com/libsndfile/libsndfile |
| libmp3lame | 3.100 (the string `LAME3.100` in `_soundfile_data/libsndfile_<arch>.so`, read from the wheel's file, both architectures; the wheel's `licensing/license_notes.md` names the licence and source) | the same shared library | LGPL-2.0-or-later | https://sourceforge.net/p/lame/svn/HEAD/tree/ |
| libmpg123 | 1.32.3 (the version string in the libmpg123 code of `_soundfile_data/libsndfile_<arch>.so`, next to its own messages, read from the wheel's file, both architectures; the same notes) | the same shared library | LGPL-2.1 | https://www.mpg123.de/trunk/ |
| libquadmath | 8.5.0 for `scipy.libs/libquadmath-2284e583.so.0.0.0` (the name of its debug file inside the library reads `8.5.0-28.el8_10.alma.1`); `scipy.libs/libquadmath-96973f99-934c22de.so.0.0.0` carries no version string, so no version is stated for it | inside the scipy wheel for x86_64 only (`scipy.libs/libquadmath*.so`; the arm64 wheel and both numpy wheels do not hold it); the wheel's `scipy-1.18.1.dist-info/LICENSE.txt` names it and gives the licence text | LGPL-2.1-or-later | https://gcc.gnu.org/git/?p=gcc.git;a=tree;f=libquadmath |
| libsoxr (the SoX Resampler Library) | 0.1.3-28-g88eeb1a (read from `soxr.__libsoxr_version__`) | inside the wheel `soxr` 1.2.0 (the abi3 wheel built for CPython 3.12 and newer), as `soxr/soxr_ext.abi3.so`; the wheel's `soxr-1.2.0.dist-info/licenses/COPYING.LGPL` is the LGPL-2.1 text (sha256 `20e50fe7aae3e56378ebf0417d9de904f55a0e61e4df315333e632a4d3555d95`) | LGPL-2.1-or-later | https://github.com/dofuuz/python-soxr (the wheel's source, with libsoxr) and https://sourceforge.net/p/soxr/code/ |

libsndfile's other bundled libraries (libFLAC, libogg, libopus, libvorbis) are BSD-3-Clause; the wheel's `licensing/license_notes.md` lists each one's copyright and source.

The numpy and scipy wheels bundle OpenBLAS (BSD-3-Clause; `numpy.libs/libscipy_openblas64_.so`, `scipy.libs/libscipy_openblas.so`), and the scipy wheels the GCC
runtime library libgfortran (GPL-3.0-or-later with the GCC Runtime Library Exception 3.1) and, in the x86_64 wheel only, libquadmath (LGPL-2.1-or-later). They are separate
files in `numpy.libs/` and `scipy.libs/`, unmodified; each wheel's own licence file carries the texts (numpy's `numpy-2.5.5.dist-info/licenses/LICENSE.txt`, sha256
`fbc539f47d0cf83bc61378080fb873d5c14630126cacbfe754035c3926daa5ec`; scipy's `scipy-1.18.1.dist-info/LICENSE.txt`, `17e7db9ffa4913121fa2df484633a362456a482da736c99db4711a98473770ea`).
The licence of numpy, 2.5.5, is the one the renderer's notice (`providers/renderer/NOTICE-scan.md`) already records.

## What the image installs or fetches, and under which licence

| What | Version | Where the build gets it | Licence |
|------|---------|-------------------------|---------|
| python3 (CPython) | 3.13.5 (Debian trixie) | the pinned Debian snapshot (`DEBIAN_SNAPSHOT` of the `Dockerfile`); apt checks the archive's signature | PSF-2.0 |
| ca-certificates | the snapshot's | the same snapshot | MPL-2.0 for the certificate bundle, GPL-2.0-or-later for the scripts (Debian copyright file) |
| librosa | 1.0.1 | `files.pythonhosted.org`, pinned by size and sha256 in `wheel-pin.json`; unpacked by `_fetch_wheels.py`, never by pip | ISC |
| numpy, scipy | 2.5.5, 1.18.1 | the same | BSD-3-Clause (numpy's metadata also lists 0BSD, MIT, Zlib, CC0-1.0 for bundled parts) |
| numba, llvmlite | 0.68.1, 0.50.0 | the same | numba BSD-2-Clause; llvmlite BSD-2-Clause, and Apache-2.0 with the LLVM exception for the LLVM it bundles |
| joblib, pooch, lazy_loader, decorator | 1.5.3, 1.9.0, 0.6, 5.3.2 | the same | BSD-3-Clause (joblib, pooch, lazy_loader), BSD-2-Clause (decorator) |
| msgpack | 1.2.4 | the same | Apache-2.0 |
| soundfile, soxr | 0.14.0, 1.2.0 | the same | soundfile BSD-3-Clause, bundling libsndfile (LGPL-2.1, above); soxr LGPL-2.1-or-later (above) |
| cffi, pycparser | 2.1.1, 3.12 | the same | MIT-0, BSD-3-Clause (soundfile imports cffi; cffi imports pycparser) |
| packaging, platformdirs | 26.4, 4.15.0 | the same | Apache-2.0 OR BSD-2-Clause, MIT (pooch and lazy_loader import them) |
| typing_extensions | 4.16.0 | the same | PSF-2.0 (numba and scipy import it) |

The wheels are the import closure of `import librosa`, `librosa.pyin` and `librosa.feature.rms`, found by importing in the built image (`_prosody.py --selfcheck` runs
at build and stops it when one is missing). scikit-learn, threadpoolctl and audioread are not installed: librosa 1.0.1 loads them only for functions the verb does not call.
Packages are never installed with pip, at build or at run.
