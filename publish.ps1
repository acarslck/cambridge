$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Push-Location $repoRoot

try {
    $branch = (git branch --show-current).Trim()
    if ($LASTEXITCODE -ne 0) {
        throw "Git dalı okunamadı."
    }
    if ($branch -ne "main") {
        throw "Bu script main dalı için hazırlandı. Geçerli dal: $branch"
    }

    git diff --cached --quiet
    if ($LASTEXITCODE -eq 1) {
        throw "Önceden stage edilmiş değişiklikler var. Önce bunları commit edin veya stage'den çıkarın."
    }
    if ($LASTEXITCODE -ne 0) {
        throw "Git stage durumu kontrol edilemedi."
    }

    Write-Host "GitHub'a gönderilecek çalışma ağacı:"
    git status --short
    if ($LASTEXITCODE -ne 0) {
        throw "Git çalışma ağacı okunamadı."
    }

    $confirmation = Read-Host "Tüm değişiklikleri stage edip main dalına göndermek için Y yazın"
    if ($confirmation -notmatch "^(y|yes)$") {
        Write-Host "İşlem iptal edildi."
        return
    }

    git add --all
    if ($LASTEXITCODE -ne 0) {
        throw "Dosyalar stage edilemedi."
    }

    $stagedFiles = git diff --cached --name-only
    if ($LASTEXITCODE -ne 0) {
        throw "Stage edilmiş dosyalar listelenemedi."
    }
    if ($stagedFiles) {
        Write-Host "Commit edilecek dosyalar:"
        $stagedFiles
        $message = Read-Host "Commit mesajı (boş bırakırsanız varsayılan kullanılır)"
        if ([string]::IsNullOrWhiteSpace($message)) {
            $message = "Prepare CamBridge for GitHub release"
        }

        git commit -m $message
        if ($LASTEXITCODE -ne 0) {
            throw "Commit oluşturulamadı."
        }
    }
    else {
        Write-Host "Yeni kaynak değişikliği yok; commit ve push atlandı."
    }

    git push -u origin main
    if ($LASTEXITCODE -ne 0) {
        throw "main dalı push edilemedi."
    }
    Write-Host "main dalı GitHub ile eşitlendi."

    $tag = Read-Host "Release yayımlamak için etiket girin (ör. v1.0.0); atlamak için boş bırakın"
    if ([string]::IsNullOrWhiteSpace($tag)) {
        Write-Host "Release etiketi oluşturulmadı."
        return
    }
    if ($tag -notmatch "^v\d+\.\d+\.\d+$") {
        throw "Etiket v1.0.0 biçiminde olmalı."
    }

    $localTag = git tag --list $tag
    if ($LASTEXITCODE -ne 0) {
        throw "Yerel etiketler kontrol edilemedi."
    }

    $remoteTag = git ls-remote --tags origin "refs/tags/$tag"
    if ($LASTEXITCODE -ne 0) {
        throw "Uzak etiketler kontrol edilemedi."
    }

    if (-not $remoteTag) {
        if (-not $localTag) {
            git tag $tag
            if ($LASTEXITCODE -ne 0) {
                throw "Release etiketi oluşturulamadı."
            }
        }
        git push origin $tag
        if ($LASTEXITCODE -ne 0) {
            throw "Etiket push edilemedi. Yerel etiket: $tag"
        }
        Write-Host "Etiket gönderildi; GitHub Actions derlemesi birkaç dakika sürebilir."
    }
    else {
        if (-not $localTag) {
            git fetch origin "refs/tags/${tag}:refs/tags/${tag}"
            if ($LASTEXITCODE -ne 0) {
                throw "Mevcut uzak etiket indirilemedi: $tag"
            }
        }

        if (Get-Command gh -ErrorAction SilentlyContinue) {
            gh workflow run release.yml --ref main --field "tag=$tag"
            if ($LASTEXITCODE -ne 0) {
                throw "GitHub Actions iş akışı başlatılamadı."
            }
            Write-Host "Mevcut etiket için GitHub Actions yeniden başlatıldı."
        }
        else {
            Write-Host "Etiket GitHub'da zaten var: $tag"
            Write-Host "Yeniden derlemek için GitHub > Actions > Build Windows release > Run workflow bölümünü açın ve bu etiketi girin."
        }
    }
}
finally {
    Pop-Location
}
