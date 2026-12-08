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
    if (-not $stagedFiles) {
        Write-Host "Gönderilecek yeni değişiklik yok."
        return
    }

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

    git push -u origin main
    if ($LASTEXITCODE -ne 0) {
        throw "main dalı push edilemedi."
    }
    Write-Host "Kaynak kod GitHub'a gönderildi."

    $tag = Read-Host "Release yayımlamak için etiket girin (ör. v1.0.0); atlamak için boş bırakın"
    if ([string]::IsNullOrWhiteSpace($tag)) {
        Write-Host "Release etiketi oluşturulmadı."
        return
    }
    if ($tag -notmatch "^v\d+\.\d+\.\d+$") {
        throw "Etiket v1.0.0 biçiminde olmalı."
    }

    $existingTag = git tag --list $tag
    if ($LASTEXITCODE -ne 0) {
        throw "Yerel etiketler kontrol edilemedi."
    }
    if ($existingTag) {
        throw "Bu etiket zaten yerelde var: $tag"
    }

    git tag $tag
    if ($LASTEXITCODE -ne 0) {
        throw "Release etiketi oluşturulamadı."
    }
    git push origin $tag
    if ($LASTEXITCODE -ne 0) {
        throw "Etiket push edilemedi. Yerel etiket: $tag"
    }

    Write-Host "Etiket gönderildi. GitHub Actions Windows .exe dosyasını oluşturup Release'i yayımlayacak."
}
finally {
    Pop-Location
}
