"""인수인계 노트 시제품 자동 점검 스크립트.

요구사항 정의서(과제 2)의 검증 기준을 브라우저에서 그대로 실행해 통과 여부를 출력한다.

사용법
    pip install playwright && playwright install chromium
    python check_site.py                 # 같은 폴더의 index.html을 점검
    python check_site.py 경로/index.html   # 다른 파일을 점검
    python check_site.py --md test-results.md   # 결과를 표로 저장

주의: 이 스크립트는 사람이 직접 하는 확인(실제 휴대전화, 다른 브라우저)을 대신하지 않는다.
"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

args = sys.argv[1:]
md_out = None
if '--md' in args:
    i = args.index('--md'); md_out = args[i + 1]; del args[i:i + 2]
target = Path(args[0]) if args else Path(__file__).with_name('index.html')
URL = target.resolve().as_uri()

results = []  # (요구사항 ID, 확인 내용, 통과 여부)


def ok(rid, name, cond):
    results.append((rid, name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + f'[{rid}] {name}')


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 844})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.goto(URL); pg.evaluate('localStorage.clear()'); pg.reload()

    role = lambda r: pg.click(f'[data-act="role-{r}"]')
    setprev = lambda i: pg.select_option('#prev-idx', str(i))
    count = lambda: pg.inner_text('.count')
    open_tools = lambda: pg.evaluate("document.getElementById('tools').open=true")

    # ---- FR-01: 요청 보내기 -> 답변 -> 기록 반영
    pg.click('[data-act="open"][data-id="a1"]'); pg.click('[data-act="open-ask"]')
    pg.fill('#t-ask-a1', '예산 집행 내역을 어떤 기준으로 나눴는지 알고 싶어요'); pg.click('[data-act="submit"]')
    t = pg.inner_text('#app')
    ok('FR-01', '요청 직후 "답변 대기", 현재 담당 26-1기, 기한 3일이 표시된다', '답변 대기' in t and '26-1기 전임 운영진' in t and '3일' in t)
    role('prev'); setprev(0)
    ok('FR-01', '전임(26-1기) 받은 요청에 1건이 보인다', count() == '1')
    pg.fill('[id^="t-ans-"]', '행사비는 대관료, 간식, 상품으로 나눠 집행했어요.')
    pg.fill('[id^="l-ans-"]', 'https://example.com/budget'); pg.click('[data-act="submit"]')
    role('new'); pg.click('[data-act="open"][data-id="a1"]'); t = pg.inner_text('#app')
    ok('FR-01', '답변이 기록 하단에 추가되고 상태가 "답변 완료"가 되며 참고 링크가 표시된다',
       '행사비는 대관료' in t and '답변 완료' in t and pg.locator('a[href="https://example.com/budget"]').count() == 1)

    # ---- NFR-02: 개인정보 경고
    pg.click('[data-act="open-ask"]'); pg.fill('#t-ask-a1', '뒤풀이 장소를 정한 이유가 궁금해요'); pg.click('[data-act="submit"]')
    role('prev'); setprev(0)
    pg.fill('[id^="t-ans-"]', '담당은 김민준 씨였고 연락처는 010-1234-5678 입니다'); pg.click('[data-act="submit"]')
    ok('NFR-02', '이름·연락처가 있으면 경고가 뜨고 자동으로 등록되지 않는다',
       '개인정보로 보이는 내용' in pg.inner_text('#app') and pg.locator('[data-act="submit-force"]').count() == 1 and count() == '1')
    pg.click('[data-act="warn-edit"]')
    ok('NFR-02', '[수정]을 누르면 입력창으로 돌아가고 쓴 내용이 남아 있다',
       pg.locator('.warnbox').count() == 0 and '010-1234-5678' in pg.input_value('[id^="t-ans-"]'))
    pg.click('[data-act="submit"]'); pg.click('[data-act="submit-force"]')
    ok('NFR-02', '[그래도 등록]을 누르면 등록된다', count() == '0')
    role('new'); pg.click('[data-act="open"][data-id="a1"]'); pg.click('[data-act="open-ask"]')
    pg.fill('#t-ask-a1', '숙소는 어떻게 골랐나요'); pg.click('[data-act="submit"]')
    role('prev'); setprev(0)
    pg.fill('[id^="t-ans-"]', '후기 평점이 높은 곳 위주로 골랐어요.'); pg.click('[data-act="submit"]')
    ok('NFR-02', '일반 문장은 경고 없이 바로 등록된다', count() == '0' and pg.locator('.warnbox').count() == 0)

    # ---- NFR-01: 접근 제어
    pg.click('[data-act="tab"][data-v="list"]')
    ok('NFR-01', '임기 만료 전임에게 [신규 활동 등록] 버튼이 비활성이다', pg.locator('#btn-new-activity').is_disabled())
    pg.click('[data-act="open"][data-id="a2"]'); t = pg.inner_text('#app')
    ok('NFR-01', '타인이 작성한 기록은 본문이 가려지고 "열람 권한이 없습니다"가 표시된다', '열람 권한이 없습니다' in t and '안건 3개' not in t)
    pg.click('[data-act="back"]'); pg.click('[data-act="open"][data-id="a1"]'); pg.click('[data-act="open-supp"]')
    pg.fill('[id^="t-supp-"]', '추가로, 뒤풀이는 2시간 진행했어요.'); pg.click('[data-act="submit"]')
    pg.click('[data-act="back"]'); pg.click('[data-act="open"][data-id="a1"]')
    ok('NFR-01', '본인이 작성한 기록에는 보충 내용을 등록할 수 있다', '2시간 진행' in pg.inner_text('#app'))
    role('new')
    ok('NFR-01', '(대조) 신임 운영진에게는 [신규 활동 등록] 버튼이 활성이다', pg.locator('#btn-new-activity').is_enabled())

    # ---- FR-02: 이전 기수로 넘기기
    open_tools(); pg.click('[data-act="reset"]')
    pg.click('[data-act="open"][data-id="a3"]'); pg.click('[data-act="open-ask"]')
    pg.fill('#t-ask-a3', '숙소 선정 기준을 알려주세요'); pg.click('[data-act="submit"]')
    role('prev'); setprev(0)
    ok('FR-02', '26-1기 화면에 요청이 보이고, 다른 기수가 쓴 기록 본문은 가려진다', '숙소 선정 기준' in pg.inner_text('#app') and '본문은 가려집니다' in pg.inner_text('#app'))
    pg.click('[data-act="decline"]'); setprev(1)
    ok('FR-02', '26-1기가 "답변 불가"를 누르면 25-2기 화면에 요청이 보인다', count() == '1')
    setprev(0)
    ok('FR-02', '넘어간 뒤 26-1기 화면에서는 요청이 사라진다', count() == '0')
    open_tools(); pg.click('[data-act="expire"]'); setprev(1)
    ok('FR-02', '25-2기의 기한이 지나면 25-2기 화면에서 요청이 사라진다', count() == '0')
    setprev(2)
    ok('FR-02', '기한 경과로 25-1기에게 요청이 넘어간다', count() == '1')
    pg.click('[data-act="decline"]'); setprev(3)
    ok('FR-02', '세 번째까지 답하지 못하면 네 번째(24-2기)에게는 요청이 가지 않는다', count() == '0' and '온 요청이 없습니다' in pg.inner_text('#app'))
    role('new'); pg.click('[data-act="tab"][data-v="mine"]')
    ok('FR-02', '신임 화면에 "정보 없음"이 표시된다', '정보 없음' in pg.inner_text('#app'))

    # ---- 화면 폭
    pg.set_viewport_size({'width': 320, 'height': 700})
    ok('화면', '320px 폭에서 가로로 밀어야 하는 부분이 없다', pg.evaluate('document.documentElement.scrollWidth<=document.documentElement.clientWidth'))
    ok('화면', '자바스크립트 오류가 없다', not errs)
    b.close()

passed = sum(1 for _, _, c in results if c)
print(f'\n{passed} / {len(results)} 통과')

if md_out:
    from datetime import date
    lines = [f'| 요구사항 | 확인 내용 | 결과 |', '|---|---|---|']
    lines += [f'| {r} | {n} | {"통과" if c else "실패"} |' for r, n, c in results]
    Path(md_out).write_text('\n'.join(lines) + f'\n\n점검일: {date.today()} / 합계: {passed} / {len(results)} 통과\n', encoding='utf8')
sys.exit(0 if passed == len(results) else 1)
