# 라이선스 사본

`packaging/build.py`는 설치 파일에 Python과 Tcl/Tk의 라이선스를 넣습니다. 빌드하는 PC의 Python에 있는 것을 먼저 쓰고, 없을 때만 여기 있는 것을 씁니다. Python은 설치한 방법과 버전에 따라 문서가 없기도 합니다.

| 파일 | 가져온 곳 |
|---|---|
| `python-3.12.txt` | Python 3.12의 `LICENSE.txt` (3.11도 같은 글) |
| `python-3.13.txt` | Python 3.13의 `LICENSE.txt` |
| `python-included-3.12.txt` | Python 3.12.3 문서의 `license.rst` (OpenSSL 등 Python에 든 것) |
| `tk-8.6.txt` | Tk 8.6.14의 `license.terms` |

이름의 번호는 그 글의 버전입니다. 같은 번호가 없으면 가장 가까운 것을 쓰고, 넣은 파일의 첫 줄과 빌드의 마지막 줄에 그렇게 적습니다. 릴리스할 설치 파일이라면 그 줄이 나오지 않아야 합니다.

문서가 있는 PC에서 `python packaging/licenses.py`를 실행하면 그 Python의 사본을 여기에 더합니다.
