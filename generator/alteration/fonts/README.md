# fonts/

4단계(폰트 맞추기)에서 쓰는 윈도우 글꼴. 라이선스 때문에 저장소에는 넣지 않았습니다. 윈도우 `C:\Windows\Fonts` 에서 복사해 둡니다.

- gulim.ttc   굴림, 굴림체, 돋움, 돋움체
- batang.ttc  바탕, 바탕체, 궁서, 궁서체
- malgun.ttf, malgunbd.ttf, malgunsl.ttf  맑은 고딕 (보통, 굵게, 얇게)

Arial, Times New Roman, Courier New, Tahoma, Verdana는 맥에 이미 있어서 넣지 않았습니다.
확인: `.venv/bin/python -c "import sys; sys.path.insert(0,'generator/alteration/forge'); import genpath, font_match as FM; print(*[n for p,i,n in FM.candidates()], sep='\n')"` 결과에 위 글꼴이 보이면 됩니다.
