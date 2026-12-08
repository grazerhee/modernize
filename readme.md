# The Wagtail Bakery — 현대화판 (Wagtail 8.1 · Django 6.0 · Python 3.12)

[Wagtail CMS](https://github.com/wagtail/wagtail) 공식 예제 사이트 [wagtail/bakerydemo](https://github.com/wagtail/bakerydemo)의
2022-04-11 판(`64a1021`)을 **유저가 쓰는 기능은 그대로 둔 채** 현행 판으로 올린 저장소다.
빵 · 매장 · 블로그 · 갤러리를 보고, 검색하고, 문의를 보내는 사이트와, 페이지 · 그림을 JSON으로 내주는 외부 연동 API가 있다.

올리기 전에 지금 동작을 테스트로 고정하고(기대값 = 2022년 사이트가 실제로 낸 결과), 목표 판으로 한 번에 올린 뒤 그 테스트가 모두 통과하게 고쳤다.

| | 2022 원본 (`legacy-start` 태그) | 지금 |
|---|---|---|
| Python | 3.10 | **3.12** |
| Django | 4.0.10 | **6.0** |
| Wagtail | 2.16.3 | **8.1** |
| Pillow | 9.5 (알려진 취약점 다수) | **13.0** |
| 화면 JS | jQuery 1.12.4 · bootstrap.js 3.3.7 · IE8용 html5shiv · respond | 바닐라 JS `static/js/navigation.js` (html5shiv · respond는 IE 조건부 주석 안에 남아 있다) |
| 아이콘 | `wagtailfontawesome` 패키지 | 같은 FontAwesome 4.7 파일을 `static/wagtailfontawesome/`에 그대로 |
| 테스트 | 0개 | 기능 고정 테스트 13개 |
| 알려진 취약점(pip-audit) | 100건 넘음 | 0건 (2026-12 기준) |

**목차**: [빠른 시작](#빠른-시작) · [테스트](#테스트) · [구조](#구조) · [설정과 환경 변수](#설정과-환경-변수) · [배포 (Docker · Heroku)](#배포-docker--heroku) · [올리면서 정한 것](#올리면서-정한-것) · [그 밖의 메모](#그-밖의-메모)

# 빠른 시작

필요한 것: **Python 3.12**, git.

```bash
git clone https://github.com/grazerhee/modernize.git
cd modernize

python -m venv .venv                 # Windows: py -3.12 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements/lock.txt # 검증한 판 그대로. 범위만 맞추려면 requirements/base.txt

python manage.py migrate
python manage.py load_initial_data   # 예제 데이터: 페이지 31 · 이미지 37
python manage.py runserver
```

- 사이트: http://127.0.0.1:8000/ · 관리 화면: http://127.0.0.1:8000/admin/
- 관리자 계정: `admin / changeme` — 예제 데이터의 계정이다. 남에게 보이는 곳에 띄우기 전에 비밀번호를 바꾼다.
- 매장 페이지의 Google 지도는 키가 있어야 그려진다: 저장소 맨 위에 `.env`를 만들고 `GOOGLE_MAP_API_KEY=<내 키>`를 적는다(`.env`는 git이 무시한다). 키가 없어도 나머지 화면은 그대로 뜬다.
- 기본 설정은 `bakerydemo.settings.dev`(DEBUG 켬, SQLite 파일 `bakerydemodb`, 메일은 콘솔로 출력)다.

# 테스트

```bash
python manage.py test bakerydemo.tests
```

유저 기능과 API를 **바꾸지 않았다는 증거**로 쓰는 기능 중심 테스트다. 코드 내부가 아니라 바깥에서 보이는 결과를 비교한다.

| 테스트 | 무엇을 지키나 |
|---|---|
| 화면 | 페이지 30개, 페이지 넘김, 블로그 태그, 검색, 404, 리디렉션, sitemap의 HTML 구조와 글자 |
| 정적 파일 | 페이지가 불러오는 CSS · JS · 글꼴 파일의 SHA-256 |
| 문의 폼 | 정상 제출(저장된 내용 · 보낸 메일 · 감사 화면), 잘못된 입력 세 가지 |
| 검색 기록 | 검색하면 검색어 조회수가 오른다 |
| 외부 연동 API | `/api/v2/pages/` · `/api/v2/images/`의 목록 · 필터 · 검색 · 상세 응답 JSON |
| DB 데이터 | 모델별 수, 모든 페이지 · 스니펫 · 이미지 · 컬렉션 · 태그의 값 |

- 기대값은 `bakerydemo/tests/snapshots/*.json`에 있다. 2022년 사이트에서 기록했고, 바꾼 것은 사람이 결정한 경우뿐이다(각각 커밋 메시지에 이유가 있다).
- 테스트는 작업본 DB(`bakerydemodb`)와 `media/`를 **임시 폴더에 복사해서** 돈다. 작업본은 건드리지 않는다(`bakerydemo/tests/runner.py`). 그래서 `load_initial_data`를 먼저 해 둬야 한다.
- 매장의 「지금 열림/닫힘」은 시계를 수요일 10:00으로 고정해 본다.
- 동작을 **일부러** 바꿨다면 `RECORD_SNAPSHOTS=1 python manage.py test bakerydemo.tests`로 다시 기록하고, 바뀐 기대값만 확인해 따로 커밋한다.

# 구조

```
manage.py
requirements/
  base.txt       설치 범위 (Django 6.0 · Wagtail 8.1 · django-debug-toolbar · django-dotenv)
  lock.txt       검증한 설치 판 전체
  production.txt 배포용: lock.txt + gunicorn · whitenoise · psycopg · redis · django-storages · elasticsearch
bakerydemo/
  settings/      base · dev(기본) · production(환경 변수로 비밀값을 받는다)
  urls.py        /admin/ · /django-admin/ · /api/v2/ · /search/ · /sitemap.xml · 나머지는 Wagtail 페이지 트리
  api.py         외부 연동 API: pages · images · documents
  base/          홈 · 일반 페이지 · 갤러리 · 문의 폼, 사람 · 바닥글 스니펫, 관리 메뉴(wagtail_hooks), 예제 데이터(fixtures/)
  breads/        빵 목록(한 쪽 12개) · 빵 상세, 원산지 · 종류 · 재료
  locations/     매장 목록 · 상세(영업시간, 「지금 열림」, Google 지도)
  blog/          블로그 목록 · 글 · 태그 모음(/blog/tags/<태그>/)
  search/        사이트 검색
  templates/     Django 템플릿 (Bootstrap 3 CSS)
  static/        CSS · 글꼴 · FontAwesome 4.7 · js/navigation.js
  tests/         기능 고정 테스트 · 기대값 · 테스트 러너
```

## 유저가 쓰는 화면

| 주소 | 화면 |
|---|---|
| `/` | 홈: 히어로, 소개, 빵 · 매장 · 블로그 추천 |
| `/breads/` · `/breads/<빵>/` | 빵 목록(`?page=`) · 상세 |
| `/locations/` · `/locations/<매장>/` | 매장 목록 · 상세 |
| `/blog/` · `/blog/<글>/` · `/blog/tags/<태그>/` | 블로그 |
| `/gallery/` · `/about/` | 갤러리 · 소개 |
| `/contact-us/` | 문의 폼(제출하면 저장 + 메일) |
| `/search/?q=` | 검색(블로그 · 빵 · 매장) |

## 외부 연동 API

`/api/v2/pages/`, `/api/v2/images/`, `/api/v2/documents/` — Wagtail API v2. 목록은 `?limit=`(최대 20) · `?offset=`, `?type=breads.BreadPage&fields=*`, `?child_of=`, `?descendant_of=`, `?order=`, `?search=`, 상세는 `/<id>/`, 주소로 찾기는 `/api/v2/pages/find/?html_path=/breads/`(상세로 리디렉션).

# 설정과 환경 변수

`manage.py`와 `wsgi.py`가 저장소 맨 위의 `.env`를 읽는다([django-dotenv](https://github.com/jpadilla/django-dotenv)).

| 변수 | 쓰는 곳 | 뜻 |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | 모두 | 기본 `bakerydemo.settings.dev` |
| `GOOGLE_MAP_API_KEY` | 모두 | 매장 지도 키. 없으면 빈 값 |
| `DJANGO_SECRET_KEY` | production | 없으면 실행할 때마다 새로 만든다(세션이 풀린다) |
| `DJANGO_DEBUG` | production | `on`일 때만 DEBUG |
| `DJANGO_ALLOWED_HOSTS` | production | `;`로 나눈 호스트 목록 |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | production | `;`로 나눈 출처 목록(예: `https://bakery.example.com`) |
| `DJANGO_SECURE_SSL_REDIRECT`, `DJANGO_LOG_LEVEL` | production | |
| `DATABASE_URL` | production | 예: `postgres://user:pw@host/db`. 없으면 SQLite 파일 |
| `CACHE_URL` | production | 예: `redis://redis:6379`. 없으면 메모리 캐시 |
| `ELASTICSEARCH_URL` | production | 예: `https://user:pw@host:9200`. 없으면 DB 검색 |
| `AWS_STORAGE_BUCKET_NAME` (+ `AWS_ACCESS_KEY_ID` · `AWS_SECRET_ACCESS_KEY` · `AWS_REGION`) | production | 미디어를 S3에. 없으면 로컬 디스크 |
| `GS_BUCKET_NAME`, `GS_PROJECT_ID` | production | 미디어를 Google Cloud Storage에 |
| `WAGTAILADMIN_BASE_URL` | production | 관리 알림 메일 속 주소 |
| `DJANGO_LOAD_INITIAL_DATA` | Docker | `on`이면 컨테이너가 뜰 때 예제 데이터를 넣는다 |

`DATABASE_URL` · `CACHE_URL` · 로컬 디스크 미디어는 CI에서 Docker로 확인한다. Elasticsearch · S3 · GCS는 설정이 만들어지는 것까지만 확인했다(실제 서비스에 붙여 보지 않았다).

`settings/base.py`의 `SECRET_KEY`는 원본의 공개 데모 값이라 **개발용으로만** 쓴다.

# 배포 (Docker · Heroku)

## Docker

```bash
DJANGO_LOAD_INITIAL_DATA=on docker compose up --build   # 처음 한 번: 예제 데이터까지
docker compose up                                       # 그다음부터
```

- http://127.0.0.1:8000/ — 포트는 이 컴퓨터(127.0.0.1)에만 연다.
- 컨테이너 3개: `app`(Python 3.12 · gunicorn), `db`(PostgreSQL 17), `redis`(Redis 7). DB와 미디어는 볼륨(`db-data` · `media-root`)에 남는다.
- 설정은 `bakerydemo.settings.production`. 정적 파일은 이미지를 만들 때 모아 WhiteNoise가 내고, 미디어는 버킷이 없으면 Django가 직접 낸다(데모용; 트래픽이 많으면 S3 · GCS를 쓴다).
- `docker-compose.yml`의 `changeme` 비밀번호 · 비밀 키는 데모 값이다. 바깥에 띄울 때는 바꾼다.
- Maps 키: `GOOGLE_MAP_API_KEY=<키> docker compose up` (또는 저장소 맨 위 `.env`. `.env`는 이미지에 들어가지 않는다).

## Heroku

`Procfile`(release: migrate, web: gunicorn), `app.json`(유료 Postgres `essential-0`, 비밀 키 자동 생성, 처음 배포 때 예제 데이터), `.python-version`(3.12), 맨 위 `requirements.txt`(→ `production.txt`)를 현행 Heroku 형식에 맞췄다. **Heroku에서는 돌려 보지 않았다.** Heroku 디스크는 재시작하면 지워지므로 업로드한 그림을 남기려면 `AWS_STORAGE_BUCKET_NAME` 등을 넣는다.

## CI (GitHub Actions)

`.github/workflows/ci.yml`이 push마다 돈다.

- **tests**: Python 3.12 + `lock.txt` → `check` · `makemigrations --check` → 새 DB에 `load_initial_data` → 기능 고정 테스트 13개
- **docker**: `docker compose up --build` → `check --deploy` → 사이트 전체를 따라가며 깨진 페이지 · 그림 · 정적 파일이 없는지(wget) → 주요 주소 200

## 지운 것

2022 판에 있던 `Vagrantfile` · `vagrant/`(Debian 9 상자, 지원 끝), `.gitpod.yml` · `.gitpod.dockerfile`(Gitpod Classic 종료), `.travis.yml`(travis-ci.org 종료, 원본 Docker Hub로 올리던 것), `runtime.txt`(→ `.python-version`). 로컬 개발은 [빠른 시작](#빠른-시작)이나 Docker로 한다.

# 올리면서 정한 것

테스트가 통과하게 하려고, 또는 사람이 결정해서 한 일이다. 자세한 이유는 각 커밋 메시지에 있다.

- **화면 그대로 두기**
  - StreamField 블록 감싸개: 새 Wagtail이 붙이는 `w-block-*` 클래스 없이 예전 마크업으로 낸다(`base/blocks.py`).
  - 문의 폼 이메일 칸: Django 5+가 붙이는 `maxlength` 속성만 뺐다. 서버의 320자 제한은 그대로다(`base/models.py`).
  - FontAwesome: 패키지를 빼고 같은 파일을 같은 주소에 바이트 그대로 둔다.
- **API 그대로 두기**: `find/`는 예전처럼 쿼리 없는 상세 주소로 리디렉션한다(`api.py`).
- **검색은 고쳐진 쪽을 받아들였다**: 2022 SQLite 검색 색인은 종류가 다른 객체를 id로 섞어, 「bread」 검색에 본문에 bread가 없는 Bagel이 걸렸다(이미지 #39 「Rye Bread」 때문). 지금은 걸리지 않고, API 검색 결과는 id 순이 아니라 관련도 순이다.
- **jQuery · bootstrap.js 제거**: ☰ 모바일 메뉴 접기와 드롭다운을 `navigation.js`로 옮겼다. 브라우저에서 열기 · 닫기 · 연속 클릭 · 바깥 클릭 · Esc · 화살표 17단계의 클래스 · aria · 높이 · 포커스가 바꾸기 전과 같다.
- **관리 화면**: 없어진 ModelAdmin 대신 스니펫 ViewSetGroup으로 「Bread Categories」 · 「Bakery Misc」 메뉴를 그대로 만들었다. 아이콘은 Wagtail 기본 아이콘으로 바꿨다.
- **예제 데이터(fixture)**: Wagtail 8 모델에 맞췄다(검색어 모델 위치, 페이지 권한 형식, 페이지 locale, StreamField 블록 id).
- **Google 지도 키**: 코드에서 빼고 환경 변수로 받는다.
- **배포**: uWSGI → gunicorn(순수 Python 휠, Heroku 기본), Elasticsearch 5 → 8(`ELASTICSEARCH_URL` 하나로; 예전 AWS 서명 연결은 뺐다), django-redis · django-cache-url → Django 내장 Redis 캐시, `STATICFILES_STORAGE` · `DEFAULT_FILE_STORAGE` → `STORAGES`(Django 5.1에서 없어짐).

# 그 밖의 메모

### 검색

Elasticsearch 없이 Wagtail의 DB 검색 백엔드를 쓴다. DB 검색은 일반 `Page` 질의에서 모델별 필드를 찾지 못해서, `search/views.py`가 블로그 · 빵 · 매장 모델을 하나씩 검색해 합친다. 운영에서는 Elasticsearch/OpenSearch 백엔드와 단순한 `Page` 검색을 권한다.

### 문의 폼 메일

`dev` 설정은 `EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'`라 메일을 보내지 않고 콘솔에 찍는다. 실제로 보내려면 SMTP 백엔드와 [SMTP 설정](https://docs.djangoproject.com/en/6.0/topics/email/#smtp-backend)을 넣는다.

### 예제 데이터를 다시 내보낼 때

```bash
python -X utf8 manage.py dumpdata --natural-foreign --indent 2 \
  auth.group auth.user base blog breads locations taggit.tag \
  wagtailcore.collection wagtailcore.grouppagepermission wagtailcore.page wagtailcore.site \
  wagtailforms.formsubmission wagtailimages.image \
  wagtailsearchpromotions.query wagtailsearchpromotions.querydailyhits \
  -o bakerydemo/base/fixtures/bakerydemo.json
```

내보낼 모델을 나열한다: 제외 목록(`-e`) 방식은 Wagtail 8의 내부 표(검색 색인 · 참조 색인 · 워크플로 등)까지 내보내다 실패한다. `-X utf8`은 Windows에서 파일을 UTF-8로 쓰게 한다(없으면 cp949로 쓰다 깨진다).
내보낸 뒤 새 DB에서 `migrate` → `load_initial_data` → 테스트로 확인한다. 그림은 가로 1200px · JPEG 품질 60% 정도로 줄여서 넣는다. `media/images`(렌디션)는 git이 무시하고 `base/fixtures/media/original_images`는 저장소에 있다.

### 출처와 라이선스

- 코드: [wagtail/bakerydemo](https://github.com/wagtail/bakerydemo) `64a1021`에서 출발했다. 라이선스는 `LICENSE`(Torchbox Ltd and individual contributors)를 따른다.
- 예제 콘텐츠: 모두 퍼블릭 도메인이다. 글은 Wikipedia 또는 lorem ipsum, 그림은 Wikimedia Commons 등 저작권 없는 곳에서 왔다.
- FontAwesome 4.7: 글꼴 SIL OFL 1.1 · CSS MIT.
