"""'모의고사' 양식 (수능 시험지 모양) 테스트."""

import re
import zipfile

from hwpxwriter.exam import ExamPaper
from hwpxwriter.textbook import build_textbook, load_template, make_renderer


def _section(doc):
    import io

    with zipfile.ZipFile(io.BytesIO(doc.to_bytes())) as z:
        return z.read("Contents/section0.xml").decode(), z.read("Contents/header.xml").decode()


def _exam(n_common=4, big=(), subject=None, n_sub=2):
    lines = ["::: 시험지", "위: 2027학년도 대학수학능력시험 9월 모의평가 문제지", ":::", "\\5지선다형"]
    for i in range(1, n_common + 1):
        lines += ["::: 문제" + (" 크게" if i in big else ""), f"문제 {i} 의 값은? [2점]", "① 1 ② 2 ③ 3 ④ 4 ⑤ 5",
                  "[정답] ①", ":::"]
    if subject:
        lines.append(f"\\선택과목 {subject}")
        for i in range(n_sub):
            lines += ["::: 문제 크게", "선택 문제 [3점]", ":::"]
    return "\n".join(lines)


def test_template_has_exam():
    t = load_template("모의고사")
    assert t.exam is not None
    assert isinstance(make_renderer(t), ExamPaper)
    assert t.page.size_mm() == (297, 420)
    assert not t.warnings


def test_aliases():
    assert load_template("수능").exam is not None


def test_first_page_title_and_fonts():
    doc = build_textbook(_exam(), template="모의고사")
    sec, head = _section(doc)
    text = re.sub(r"<[^>]+>", "", sec)  # 제목 빈칸은 장평이 달라 따로 run
    assert "2027학년도 대학수학능력시험 9월 모의평가 문제지" in text
    assert "<hp:rect " in sec and 'ratio="50"' in sec  # 제 2 교시 둥근 상자
    assert "제 2 교시" in text and "홀수형" not in text  # 2028 예시문항엔 홀수형 상자 없음
    # 한글 = 신명 중명조, 영문·기호 = 한양신명조
    fonts = dict(re.findall(r'<hh:font id="(\d+)" face="([^"]+)" type="HFT"', head))
    body = [k for k, v in fonts.items() if v == "신명 중명조"][0]
    latin = [k for k, v in fonts.items() if v == "한양신명조"][0]
    assert f'<hh:fontRef hangul="{body}" latin="{latin}"' in head
    assert '<hh:slash type="CENTER"' in head  # 꼬리말 쪽/전체 칸
    assert 'numType="TOTAL_PAGE"' in sec
    assert ">5지선다형<" in sec
    assert "확인 사항" in sec


def test_slots_paginate():
    # 반 칸 4개 = 첫 쪽, 다섯째 문제는 둘째 쪽 → 쪽 나눔 1번, 머리말(쪽 번호 2) 1개
    doc = build_textbook(_exam(5), template="모의고사")
    sec, _ = _section(doc)
    assert sec.count('pageBreak="1"') == 2  # 둘째 쪽 + 정답과 해설
    assert sec.count("<hp:header ") == 2  # 둘째 쪽 머리말 + 정답 머리말


def test_subject_restarts_numbers():
    doc = build_textbook(_exam(2, subject="미적분"), template="모의고사")
    sec, _ = _section(doc)
    assert "(미적분)" in sec
    assert "3." in sec and "4." in sec  # 공통 2문제 다음 선택과목은 3번부터
    assert "「선택과목(미적분)」" in sec


def test_free_layout_big_problem_takes_column():
    t = load_template("모의고사")
    t.exam["layout"] = "free"
    tb = make_renderer(t)
    tb.build(_exam(3, big={1}))
    assert (tb.page, tb.col, tb.unit) == (1, 1, 2)


OLD_2027 = {"form": "홀수형", "label_1": "5지선다형", "label_2": "단답형", "common_short_from": 16,
            "common_slots": [1, 1, 1, 1, 1, 1, 2, 1, 1, 2, 2, 2, 2, 2, 2, 1, 1, 1, 1, 2, 2, 2]}


def _where(n_common, subject=None, n_sub=0, exam=None):
    """번호마다 (쪽, 단, 칸) 기록."""
    t = load_template("모의고사")
    t.exam.update(exam or {})
    tb = make_renderer(t)
    seen = []
    orig = tb._push

    def push(doc, slot):
        orig(doc, slot)
        seen.append((tb.subject_name, tb.page, tb.col, tb.unit_before))

    tb._push = push
    tb.build(_exam(n_common, big={1, 2, 3}, subject=subject, n_sub=n_sub))
    return seen


def test_fixed_layout_2028():
    seen = {i + 1: s[1:] for i, s in enumerate(_where(30))}
    expect = {1: (1, 0, 0), 2: (1, 0, 1), 3: (1, 1, 0), 4: (1, 1, 1), 5: (2, 0, 0), 6: (2, 0, 1), 7: (2, 1, 0),
              8: (3, 0, 0), 9: (3, 0, 1), 10: (3, 1, 0), 11: (4, 0, 0), 20: (8, 1, 0), 21: (9, 0, 0),
              22: (9, 1, 0), 23: (9, 1, 1), 24: (10, 0, 0), 25: (10, 0, 1), 26: (10, 1, 0), 27: (11, 0, 0),
              28: (11, 1, 0), 29: (12, 0, 0), 30: (12, 1, 0)}
    for n, where in expect.items():
        assert seen[n] == where, n


def test_fixed_layout_2028_labels():
    doc = build_textbook(_exam(30), template="모의고사")
    sec, _ = _section(doc)
    assert sec.count(">5지선다형<") == 1 and sec.count(">단답형<") == 1


def test_fixed_layout_2027_with_subject():
    seen = _where(22, subject="미적분", n_sub=8, exam=OLD_2027)
    common = {i + 1: s[1:] for i, s in enumerate(seen[:22])}
    # '크게' 표시는 무시되고 평가원 원본 자리대로
    assert common[1] == (1, 0, 0) and common[2] == (1, 0, 1) and common[3] == (1, 1, 0) and common[4] == (1, 1, 1)
    assert common[7] == (2, 1, 0) and common[10] == (3, 1, 0)
    assert common[15] == (6, 0, 0) and common[16] == (6, 1, 0) and common[17] == (6, 1, 1)
    assert common[20] == (7, 1, 0) and common[21] == (8, 0, 0) and common[22] == (8, 1, 0)
    sub = [s[1:] for s in seen[22:]]
    assert sub == [(p, c, 0) for p in (1, 2, 3, 4) for c in (0, 1)]


def test_quote_becomes_condition_box():
    md = _exam(1).replace("문제 1 의 값은? [2점]", "다음 조건을 만족시킨다.\n\n> (가) $a=1$\n>\n> (나) $b=2$ 이고\n> 길게 이어진다.\n\n값은? [2점]")
    sec, _ = _section(build_textbook(md, template="모의고사"))
    i = sec.find("(가)")
    tbl = sec.rfind("<hp:tbl ", 0, i)
    assert tbl != -1 and sec.find("(나)", i) < sec.find("</hp:tbl>", tbl)  # (가)·(나) 같은 상자 안
    assert "길게 이어진다." in sec


def test_pixel_match_details_2028():
    """2028 예시문항과 겹쳐 맞춘 값들: 번호 상대 크기, 어절 줄 바꿈, 안내 글, 1번 보기 너비."""
    md = _exam().replace(":::\n\\5지선다형", "안내: 이 문제지에 관한 저작권은 출제자에게 있습니다.\n:::\n\\5지선다형", 1)
    doc = build_textbook(md, template="모의고사")
    sec, head = _section(doc)
    # 번호는 13.8pt 로 보이되 줄 높이는 본문(11.5pt) 기준 → height 1150 + relSz 120
    assert re.search(r'<hh:charPr id="\d+" height="1150"[^>]*>(?:(?!</hh:charPr>).)*relSz hangul="120"', head, re.S)
    # 문제 글: 왼쪽 정렬 + 어절 단위 줄 바꿈
    assert 'breakNonLatinWord="BREAK_WORD"' in head
    # '::: 시험지' 의 안내 글이 꼬리말에 들어간다 (꼬리말을 안내 글 읽은 뒤에 만듦)
    footer = sec[sec.index("<hp:footer"):sec.index("</hp:footer>")]
    assert "출제자에게" in footer
    # 1번 보기 표는 2단 너비 (첫 문제 전에 2단이 시작됨)
    widths = [int(w) for w in re.findall(r'<hp:tbl [^>]*rowCnt="1" colCnt="5"[^>]*>\s*<hp:sz width="(\d+)"', sec)]
    t = load_template("모의고사")
    assert widths and max(widths) < t.page.text_width // 2


def test_short_answer_label_box_is_narrower():
    from hwpxwriter import units

    sec, _ = _section(build_textbook(_exam(n_common=22), template="모의고사"))
    def box_width(label):
        tc = re.search(r'<hp:tc [^>]*>(?:(?!<hp:tc ).)*?>' + label + r'<(?:(?!</hp:tc>).)*</hp:tc>', sec, re.S).group(0)
        return int(re.search(r'<hp:cellSz width="(\d+)"', tc).group(1))
    assert box_width("5지선다형") == units.mm(39)
    assert box_width("단답형") == units.mm(28)  # 원본 2028: 단답형 상자가 더 좁다


def test_suneung_equation_spacing():
    """평가원 원본과 겹쳐 맞춘 수식 손 간격 (2026-12-01, 한글 2022 로 확인)."""
    from hwpxwriter.latex import latex_to_hwp

    s = lambda tex: latex_to_hwp(tex, "수능").script  # noqa: E731
    # 기본 모양은 그대로
    assert latex_to_hwp("a_4=4a_2").script == "a _{4} = 4 a _{2}"
    assert s("a_4=4a_2") == "a _{`4} =` 4 a _{`2}"
    assert s(r"\lim_{x\to 1}(f(x)+5)=2f(1)") == (
        "lim _{x `-> ` 1} left ( f `left ( x right ) `+ 5 right ) `=` 2 f `left ( 1 right )")
    assert s("(x^2-1)(2x+5)") == "left ( x ^{`2} - 1 right ) left ( 2 x `+ 5 right )"
    assert s("y=f(x)") == "y = f `left ( x right )"  # 짧은 식은 = 뒤를 띄우지 않음
    assert s("-x+1") == "- x `+ 1"  # 단항 부호는 그대로
    # 첨자 안 괄호는 보통 괄호
    assert "^{`{1} over {6} ( x `+ a `+ b )}" in s(r"3^{\frac16(x+a+b)}")
    # 분수가 든 큰 괄호는 안쪽 여백
    assert s(r"\left(3^{\frac32}\times\sqrt3\right)") == "left ( `3 ^{`{3} over {2}} times sqrt {3} `` right )"


def test_suneung_cases_layout():
    from hwpxwriter.latex import latex_to_hwp

    eq = latex_to_hwp(r"\begin{cases}3^{\frac16 x}-a & (x\le 0)\\ 6\log_3 x-b & (x>0)\end{cases}", "수능")
    # 줄 사이 빈 줄, 중괄호 뒤 ````, 열 사이 ~~`, 낮은 칸에 보이지 않는 높이
    assert eq.script.startswith("cases{```` 3 ^{")
    assert " # & # ```` 6 `log _{`3} x" in eq.script
    assert "& ~~` left ( x leq 0 right ) {} ^{{~} atop {~}} #" in eq.script
    assert eq.script.endswith("& ~~` left ( x > 0 right )}")
    plain = latex_to_hwp(r"\begin{cases}a & b\\ c & d\end{cases}")
    assert plain.script == "cases{a & b # c & d}"
    assert eq.ascent > 1.5


def test_exam_template_uses_suneung_equations():
    from hwpxwriter.textbook import load_template

    assert load_template("모의고사").theme.equation_style == "수능"
    assert load_template("문제집").theme.equation_style == ""
