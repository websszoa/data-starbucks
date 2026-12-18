# 투썸 주간 자동 수집 워크플로 (대기)

`twosome-run.yml`은 투썸플레이스 매장을 매주 월요일 오전 8시(KST)에 자동 수집하는 GitHub Actions 워크플로입니다.

자동화 도구의 GitHub 권한에 `workflows` 쓰기 권한이 없어 `.github/workflows/`로 바로 올릴 수 없어 이 폴더에 보관합니다.

## 켜는 방법

1. GitHub 웹에서 `.github/workflows/twosome-run.yml` 파일을 만들어 이 파일 내용을 그대로 붙여 넣습니다.
   (또는 권한을 허용한 뒤 `git mv workflows-pending/twosome-run.yml .github/workflows/twosome-run.yml`)
2. **Actions → Weekly Twosome Collection → Run workflow**로 한 번 수동 실행해 결과를 확인합니다.
