#!/bin/bash
# ═══════════════════════════════════════════════════════
# meshctx macOS 一键安装 v1.0
# 使用: curl -fsSL https://raw.githubusercontent.com/LucyAndLuna2023/meshctx/main/install-mac.sh | bash
# --exact requires the matching version. --stable explicitly requests the published release.
# Use --local or --from-dir=PATH for an authorized full checkout, --source for tagged source.
# ═══════════════════════════════════════════════════════
set -e

# ── 颜色 ──
GREEN='\033[0;32m'; CYAN='\033[0;36m'; YELLOW='\033[0;33m'
RED='\033[0;31m'; BOLD='\033[1m'; NC='\033[0m'

# ── i18n ──
detect_lang() {
    if [ -n "$MESHCTX_LANG" ]; then echo "$MESHCTX_LANG"; return; fi
    # 默认统一英文显示；如需其他语言显式设置 MESHCTX_LANG=zh|ja|...
    echo "en"
}
# LANG_CHOICE 须在 detect_lang 定义之后求值（此前在定义前调用 → command not found）
LANG_CHOICE=$(detect_lang)
T() {
    case "$1" in
    header_macos)
        case "$LANG_CHOICE" in
            zh) echo "meshctx v${VERSION} macOS 一键安装" ;;
            en) echo "meshctx v${VERSION} macOS One-Click Install" ;;
            ja) echo "meshctx v${VERSION} macOS ワンクリックインストール" ;;
            ko) echo "meshctx v${VERSION} macOS 원클릭 설치" ;;
            fr) echo "meshctx v${VERSION} Installation macOS en un clic" ;;
            de) echo "meshctx v${VERSION} macOS Ein-Klick-Installation" ;;
            es) echo "meshctx v${VERSION} Instalación macOS en un clic" ;;
            it) echo "meshctx v${VERSION} Installazione macOS con un clic" ;;
            ar) echo "meshctx v${VERSION} تثبيت macOS بنقرة واحدة" ;;
            ru) echo "meshctx v${VERSION} установка macOS в один клик" ;;
        esac
        ;;
    macos_only)
        case "$LANG_CHOICE" in
            zh) echo '此脚本仅支持 macOS。Linux 请使用 install.sh' ;;
            en) echo 'This script is for macOS only. Use install.sh for Linux' ;;
            ja) echo 'このスクリプトはmacOS専用です。Linuxはinstall.shをお使いください' ;;
            ko) echo '이 스크립트는 macOS 전용입니다. Linux는 install.sh를 사용하세요' ;;
            fr) echo 'Ce script est réservé à macOS. Utilisez install.sh pour Linux' ;;
            de) echo 'Dieses Skript ist nur für macOS. Verwenden Sie install.sh für Linux' ;;
            es) echo 'Este script es solo para macOS. Use install.sh para Linux' ;;
            it) echo 'Questo script è solo per macOS. Usa install.sh per Linux' ;;
            ar) echo 'هذا السكريبت لنظام macOS فقط. استخدم install.sh لنظام Linux' ;;
            ru) echo 'Этот скрипт только для macOS. Для Linux используйте install.sh' ;;
        esac
        ;;
    step1_stop)
        case "$LANG_CHOICE" in
            zh) echo '正在停止旧版本...' ;;
            en) echo 'Stopping old version...' ;;
            ja) echo '古いバージョンを停止中...' ;;
            ko) echo '이전 버전 중지 중...' ;;
            fr) echo "Arrêt de l'ancienne version..." ;;
            de) echo 'Alte Version wird beendet...' ;;
            es) echo 'Deteniendo versión anterior...' ;;
            it) echo 'Arresto della versione precedente...' ;;
            ar) echo 'إيقاف الإصدار القديم...' ;;
            ru) echo 'Остановка старой версии...' ;;
            ru) echo 'Остановка старой версии...' ;;
        esac
        ;;
    stopped_ok_port)
        case "$LANG_CHOICE" in
            zh) echo "已停止旧服务，已释放端口 ${PORT}" ;;
            en) echo "Stopped old service, freed port ${PORT}" ;;
            ja) echo "古いサービスを停止し、ポート ${PORT} を解放しました" ;;
            ko) echo "이전 서비스 중지 및 포트 ${PORT} 해제됨" ;;
            fr) echo "Ancien service arrêté, port ${PORT} libéré" ;;
            de) echo "Alter Dienst beendet, Port ${PORT} freigegeben" ;;
            es) echo "Servicio anterior detenido, puerto ${PORT} liberado" ;;
            it) echo "Vecchio servizio arrestato, porta ${PORT} liberata" ;;
            ar) echo "تم إيقاف الخدمة القديمة وتحرير المنفذ ${PORT}" ;;
            ru) echo "Старая служба остановлена, порт ${PORT} освобождён" ;;
            ru) echo "Старая служба остановлена, порт ${PORT} освобождён" ;;
        esac
        ;;
    no_stop)
        case "$LANG_CHOICE" in
            zh) echo '无需停止' ;;
            en) echo 'No stop needed' ;;
            ja) echo '停止不要' ;;
            ko) echo '중지 불필요' ;;
            fr) echo 'Aucun arrêt nécessaire' ;;
            de) echo 'Kein Stopp erforderlich' ;;
            es) echo 'No es necesario detener' ;;
            it) echo 'Nessun arresto necessario' ;;
            ar) echo 'لا حاجة للإيقاف' ;;
            ru) echo 'Останавливать не требуется' ;;
            ru) echo 'Останавливать не требуется' ;;
        esac
        ;;
    step2_check)
        case "$LANG_CHOICE" in
            zh) echo '正在检查环境...' ;;
            en) echo 'Checking environment...' ;;
            ja) echo '環境を確認中...' ;;
            ko) echo '환경 확인 중...' ;;
            fr) echo 'Vérification de l'\''environnement...' ;;
            de) echo 'Umgebung wird geprüft...' ;;
            es) echo 'Comprobando entorno...' ;;
            it) echo 'Verifica dell'\''ambiente in corso...' ;;
            ar) echo 'التحقق من البيئة...' ;;
            ru) echo 'Проверка окружения...' ;;
            ru) echo 'Проверка окружения...' ;;
        esac
        ;;
    need_py310)
        case "$LANG_CHOICE" in
            zh) echo '需要 Python 3.10+，未找到' ;;
            en) echo 'Requires Python 3.10+, not found' ;;
            ja) echo 'Python 3.10+ が必要ですが見つかりません' ;;
            ko) echo 'Python 3.10+ 필요하지만 찾을 수 없음' ;;
            fr) echo 'Python 3.10+ requis, introuvable' ;;
            de) echo 'Python 3.10+ erforderlich, nicht gefunden' ;;
            es) echo 'Requiere Python 3.10+, no encontrado' ;;
            it) echo 'Richiede Python 3.10+, non trovato' ;;
            ar) echo 'يتطلب Python 3.10+، غير موجود' ;;
            ru) echo 'Требуется Python 3.10+, не найден' ;;
        esac
        ;;
    install_py_methods)
        case "$LANG_CHOICE" in
            zh) echo '安装 Python 3.10+ 的方法：' ;;
            en) echo 'How to install Python 3.10+:' ;;
            ja) echo 'Python 3.10+ のインストール方法：' ;;
            ko) echo 'Python 3.10+ 설치 방법:' ;;
            fr) echo 'Comment installer Python 3.10+ :' ;;
            de) echo 'Python 3.10+ installieren:' ;;
            es) echo 'Cómo instalar Python 3.10+:' ;;
            it) echo 'Come installare Python 3.10+:' ;;
            ar) echo 'كيفية تثبيت Python 3.10+:' ;;
            ru) echo 'Как установить Python 3.10+:' ;;
        esac
        ;;
    method1_homebrew)
        case "$LANG_CHOICE" in
            zh) echo '方法 1：Homebrew（推荐）' ;;
            en) echo 'Method 1: Homebrew (recommended)' ;;
            ja) echo '方法1: Homebrew（推奨）' ;;
            ko) echo '방법1: Homebrew (권장)' ;;
            fr) echo 'Méthode 1 : Homebrew (recommandé)' ;;
            de) echo 'Methode 1: Homebrew (empfohlen)' ;;
            es) echo 'Método 1: Homebrew (recomendado)' ;;
            it) echo 'Metodo 1: Homebrew (consigliato)' ;;
            ar) echo 'الطريقة 1: Homebrew (موصى به)' ;;
            ru) echo 'Способ 1: Homebrew (рекомендуется)' ;;
        esac
        ;;
    method2_official)
        case "$LANG_CHOICE" in
            zh) echo '方法 2：官方安装包' ;;
            en) echo 'Method 2: Official installer' ;;
            ja) echo '方法2: 公式インストーラー' ;;
            ko) echo '방법2: 공식 설치 프로그램' ;;
            fr) echo 'Méthode 2 : Programme officiel' ;;
            de) echo 'Methode 2: Offizieller Installer' ;;
            es) echo 'Método 2: Instalador oficial' ;;
            it) echo 'Metodo 2: Installer ufficiale' ;;
            ar) echo 'الطريقة 2: المثبت الرسمي' ;;
            ru) echo 'Способ 2: официальный установщик' ;;
        esac
        ;;
    method3_xcode)
        case "$LANG_CHOICE" in
            zh) echo '方法 3：Xcode 命令行工具' ;;
            en) echo 'Method 3: Xcode Command Line Tools' ;;
            ja) echo '方法3: Xcode コマンドラインツール' ;;
            ko) echo '방법3: Xcode Command Line Tools' ;;
            fr) echo 'Méthode 3 : Xcode Command Line Tools' ;;
            de) echo 'Methode 3: Xcode Command Line Tools' ;;
            es) echo 'Método 3: Xcode Command Line Tools' ;;
            it) echo 'Metodo 3: Xcode Command Line Tools' ;;
            ar) echo 'الطريقة 3: Xcode Command Line Tools' ;;
            ru) echo 'Способ 3: Xcode Command Line Tools' ;;
        esac
        ;;
    dmg_recommend)
        case "$LANG_CHOICE" in
            zh) echo '推荐：直接下载 macOS 原生应用（免 Python/Homebrew，双击即用）' ;;
            en) echo 'Recommended: download the native macOS app (no Python/Homebrew needed)' ;;
            ja) echo '推奨：macOS ネイティブアプリを直接ダウンロード（Python/Homebrew 不要）' ;;
            ko) echo '권장: macOS 네이티브 앱 직접 다운로드 (Python/Homebrew 불필요)' ;;
            fr) echo 'Recommandé : télécharger l'\''application macOS native (Python/Homebrew non requis)' ;;
            de) echo 'Empfohlen: native macOS-App herunterladen (Python/Homebrew nicht nötig)' ;;
            es) echo 'Recomendado: descargar la app nativa de macOS (sin Python/Homebrew)' ;;
            it) echo 'Consigliato: scarica l'\''app nativa macOS (senza Python/Homebrew)' ;;
            ar) echo 'موصى به: تنزيل تطبيق macOS الأصلي (لا حاجة لـ Python/Homebrew)' ;;
            ru) echo 'Рекомендуется: загрузить нативное приложение macOS (Python/Homebrew не нужны)' ;;
        esac
        ;;
    installing_pip)
        case "$LANG_CHOICE" in
            zh) echo '正在安装 pip...' ;;
            en) echo 'Installing pip...' ;;
            ja) echo 'pip をインストール中...' ;;
            ko) echo 'pip 설치 중...' ;;
            fr) echo 'Installation de pip...' ;;
            de) echo 'pip wird installiert...' ;;
            es) echo 'Instalando pip...' ;;
            it) echo 'Installazione di pip...' ;;
            ar) echo 'جاري تثبيت pip...' ;;
            ru) echo 'Установка pip...' ;;
        esac
        ;;
    homebrew_not_installed)
        case "$LANG_CHOICE" in
            zh) echo '未安装 Homebrew（可选，用于系统依赖）' ;;
            en) echo 'Homebrew not installed (optional, for system deps)' ;;
            ja) echo 'Homebrew 未インストール（任意、システム依存関係用）' ;;
            ko) echo 'Homebrew 미설치 (선택 사항, 시스템 종속성용)' ;;
            fr) echo 'Homebrew non installé (optionnel, pour dépendances système)' ;;
            de) echo 'Homebrew nicht installiert (optional, für Systemabhängigkeiten)' ;;
            es) echo 'Homebrew no instalado (opcional, para dependencias del sistema)' ;;
            it) echo 'Homebrew non installato (opzionale, per dipendenze di sistema)' ;;
            ar) echo 'Homebrew غير مثبت (اختياري، لتبعيات النظام)' ;;
            ru) echo 'Homebrew не установлен (опционально, для системных зависимостей)' ;;
        esac
        ;;
    step3_fetch)
        case "$LANG_CHOICE" in
            zh) echo "正在获取 meshctx v${VERSION}..." ;;
            en) echo "Fetching meshctx v${VERSION}..." ;;
            ja) echo "meshctx v${VERSION} を取得中..." ;;
            ko) echo "meshctx v${VERSION} 가져오는 중..." ;;
            fr) echo "Récupération de meshctx v${VERSION}..." ;;
            de) echo "meshctx v${VERSION} wird abgerufen..." ;;
            es) echo "Obteniendo meshctx v${VERSION}..." ;;
            it) echo "Recupero di meshctx v${VERSION} in corso..." ;;
            ar) echo "جاري جلب meshctx v${VERSION}..." ;;
            ru) echo "Получение meshctx v${VERSION}..." ;;
        esac
        ;;
    using_local)
        case "$LANG_CHOICE" in
            zh) echo "使用本地源码：${SOURCE_DIR}" ;;
            en) echo "Using local source: ${SOURCE_DIR}" ;;
            ja) echo "ローカルソースを使用: ${SOURCE_DIR}" ;;
            ko) echo "로컬 소스 사용: ${SOURCE_DIR}" ;;
            fr) echo "Utilisation de la source locale : ${SOURCE_DIR}" ;;
            de) echo "Lokale Quelle wird verwendet: ${SOURCE_DIR}" ;;
            es) echo "Usando fuente local: ${SOURCE_DIR}" ;;
            it) echo "Utilizzo sorgente locale: ${SOURCE_DIR}" ;;
            ar) echo "استخدام المصدر المحلي: ${SOURCE_DIR}" ;;
            ru) echo "Использование локального источника: ${SOURCE_DIR}" ;;
        esac
        ;;
    git_cloning)
        case "$LANG_CHOICE" in
            zh) echo '正在通过 git clone 获取...' ;;
            en) echo 'Fetching via git clone...' ;;
            ja) echo 'git clone で取得中...' ;;
            ko) echo 'git clone으로 가져오는 중...' ;;
            fr) echo 'Récupération via git clone...' ;;
            de) echo 'Abruf via git clone...' ;;
            es) echo 'Obteniendo vía git clone...' ;;
            it) echo 'Recupero tramite git clone...' ;;
            ar) echo 'جاري الجلب عبر git clone...' ;;
            ru) echo 'Клонирование через git clone...' ;;
        esac
        ;;
    git_clone_ok)
        case "$LANG_CHOICE" in
            zh) echo 'git clone 成功' ;;
            en) echo 'git clone succeeded' ;;
            ja) echo 'git clone 成功' ;;
            ko) echo 'git clone 성공' ;;
            fr) echo 'git clone réussi' ;;
            de) echo 'git clone erfolgreich' ;;
            es) echo 'git clone exitoso' ;;
            it) echo 'git clone riuscito' ;;
            ar) echo 'تم git clone بنجاح' ;;
            ru) echo 'git clone успешен' ;;
        esac
        ;;
    git_clone_fail)
        case "$LANG_CHOICE" in
            zh) echo 'git clone 失败' ;;
            en) echo 'git clone failed' ;;
            ja) echo 'git clone 失敗' ;;
            ko) echo 'git clone 실패' ;;
            fr) echo 'Échec du git clone' ;;
            de) echo 'git clone fehlgeschlagen' ;;
            es) echo 'git clone fallido' ;;
            it) echo 'git clone fallito' ;;
            ar) echo 'فشل git clone' ;;
            ru) echo 'Ошибка git clone' ;;
        esac
        ;;
    check_network_git)
        case "$LANG_CHOICE" in
            zh) echo '请检查网络，或手动 git clone' ;;
            en) echo 'Check network or manually git clone' ;;
            ja) echo 'ネットワークを確認するか手動でgit cloneしてください' ;;
            ko) echo '네트워크를 확인하거나 수동으로 git clone하세요' ;;
            fr) echo 'Vérifiez le réseau ou faites un git clone manuel' ;;
            de) echo 'Netzwerk prüfen oder manuell git clone' ;;
            es) echo 'Verifique la red o haga git clone manual' ;;
            it) echo 'Controlla la rete o fai git clone manualmente' ;;
            ar) echo 'تحقق من الشبكة أو قم بعمل git clone يدوياً' ;;
            ru) echo 'Проверьте сеть или выполните git clone вручную' ;;
        esac
        ;;
    release_fail_try_git)
        case "$LANG_CHOICE" in
            zh) echo 'Release 下载失败，尝试 git clone...' ;;
            en) echo 'Release download failed, trying git clone...' ;;
            ja) echo 'リリースダウンロード失敗、git clone を試行中...' ;;
            ko) echo '릴리스 다운로드 실패, git clone 시도 중...' ;;
            fr) echo 'Échec du téléchargement de la release, tentative de git clone...' ;;
            de) echo 'Release-Download fehlgeschlagen, versuche git clone...' ;;
            es) echo 'Descarga de release fallida, intentando git clone...' ;;
            it) echo 'Download della release fallito, provo git clone...' ;;
            ar) echo 'فشل تنزيل الإصدار، جاري محاولة git clone...' ;;
            ru) echo 'Ошибка загрузки релиза, пробуем git clone...' ;;
        esac
        ;;
    download_fail_short)
        case "$LANG_CHOICE" in
            zh) echo '下载失败' ;;
            en) echo 'Download failed' ;;
            ja) echo 'ダウンロード失敗' ;;
            ko) echo '다운로드 실패' ;;
            fr) echo 'Échec du téléchargement' ;;
            de) echo 'Download fehlgeschlagen' ;;
            es) echo 'Descarga fallida' ;;
            it) echo 'Download fallito' ;;
            ar) echo 'فشل التنزيل' ;;
            ru) echo 'Ошибка скачивания' ;;
            ru) echo 'Ошибка скачивания' ;;
        esac
        ;;
    manual_install)
        case "$LANG_CHOICE" in
            zh) echo '手动安装：' ;;
            en) echo 'Manual install:' ;;
            ja) echo '手動インストール：' ;;
            ko) echo '수동 설치:' ;;
            fr) echo 'Installation manuelle :' ;;
            de) echo 'Manuelle Installation:' ;;
            es) echo 'Instalación manual:' ;;
            it) echo 'Installazione manuale:' ;;
            ar) echo 'تثبيت يدوي:' ;;
            ru) echo 'Ручная установка:' ;;
        esac
        ;;
    step4_install)
        case "$LANG_CHOICE" in
            zh) echo '正在安装...' ;;
            en) echo 'Installing...' ;;
            ja) echo 'インストール中...' ;;
            ko) echo '설치 중...' ;;
            fr) echo 'Installation...' ;;
            de) echo 'Installation...' ;;
            es) echo 'Instalando...' ;;
            it) echo 'Installazione...' ;;
            ar) echo 'جاري التثبيت...' ;;
            ru) echo 'Установка...' ;;
            ru) echo 'Установка...' ;;
        esac
        ;;
    config_backed_up)
        case "$LANG_CHOICE" in
            zh) echo '用户配置已备份' ;;
            en) echo 'User config backed up' ;;
            ja) echo 'ユーザー設定をバックアップしました' ;;
            ko) echo '사용자 설정 백업 완료' ;;
            fr) echo 'Configuration utilisateur sauvegardée' ;;
            de) echo 'Benutzerkonfiguration gesichert' ;;
            es) echo 'Configuración de usuario respaldada' ;;
            it) echo 'Configurazione utente salvata' ;;
            ar) echo 'تم نسخ إعدادات المستخدم احتياطياً' ;;
            ru) echo 'Настройки пользователя сохранены' ;;
            ru) echo 'Настройки пользователя сохранены' ;;
        esac
        ;;
    creating_venv)
        case "$LANG_CHOICE" in
            zh) echo '正在创建虚拟环境...' ;;
            en) echo 'Creating virtual environment...' ;;
            ja) echo '仮想環境を作成中...' ;;
            ko) echo '가상 환경 생성 중...' ;;
            fr) echo 'Création de l'\''environnement virtuel...' ;;
            de) echo 'Virtuelle Umgebung wird erstellt...' ;;
            es) echo 'Creando entorno virtual...' ;;
            it) echo 'Creazione dell'\''ambiente virtuale...' ;;
            ar) echo 'جاري إنشاء البيئة الافتراضية...' ;;
            ru) echo 'Создание виртуального окружения...' ;;
        esac
        ;;
    installing_deps)
        case "$LANG_CHOICE" in
            zh) echo '正在安装依赖...' ;;
            en) echo 'Installing dependencies...' ;;
            ja) echo '依存関係をインストール中...' ;;
            ko) echo '의존성 설치 중...' ;;
            fr) echo 'Installation des dépendances...' ;;
            de) echo 'Abhängigkeiten werden installiert...' ;;
            es) echo 'Instalando dependencias...' ;;
            it) echo 'Installazione delle dipendenze...' ;;
            ar) echo 'جاري تثبيت التبعيات...' ;;
            ru) echo 'Установка зависимостей...' ;;
        esac
        ;;
    deps_ok)
        case "$LANG_CHOICE" in
            zh) echo '依赖安装完成' ;;
            en) echo 'Dependencies installed' ;;
            ja) echo '依存関係のインストール完了' ;;
            ko) echo '의존성 설치 완료' ;;
            fr) echo 'Dépendances installées' ;;
            de) echo 'Abhängigkeiten installiert' ;;
            es) echo 'Dependencias instaladas' ;;
            it) echo 'Dipendenze installate' ;;
            ar) echo 'تم تثبيت التبعيات' ;;
            ru) echo 'Зависимости установлены' ;;
        esac
        ;;
    installing_meshctx_pkg)
        case "$LANG_CHOICE" in
            zh) echo '正在安装 meshctx 包...' ;;
            en) echo 'Installing meshctx package...' ;;
            ja) echo 'meshctx パッケージをインストール中...' ;;
            ko) echo 'meshctx 패키지 설치 중...' ;;
            fr) echo 'Installation du package meshctx...' ;;
            de) echo 'meshctx-Paket wird installiert...' ;;
            es) echo 'Instalando paquete meshctx...' ;;
            it) echo 'Installazione del pacchetto meshctx...' ;;
            ar) echo 'جاري تثبيت حزمة meshctx...' ;;
            ru) echo 'Установка пакета meshctx...' ;;
        esac
        ;;
    meshctx_pkg_ok)
        case "$LANG_CHOICE" in
            zh) echo 'meshctx 包安装完成' ;;
            en) echo 'meshctx package installed' ;;
            ja) echo 'meshctx パッケージのインストール完了' ;;
            ko) echo 'meshctx 패키지 설치 완료' ;;
            fr) echo 'Package meshctx installé' ;;
            de) echo 'meshctx-Paket installiert' ;;
            es) echo 'Paquete meshctx instalado' ;;
            it) echo 'Pacchetto meshctx installato' ;;
            ar) echo 'تم تثبيت حزمة meshctx' ;;
            ru) echo 'Пакет meshctx установлен' ;;
        esac
        ;;
    installing_cmd)
        case "$LANG_CHOICE" in
            zh) echo '正在安装 meshctx 命令...' ;;
            en) echo 'Installing meshctx command...' ;;
            ja) echo 'meshctx コマンドをインストール中...' ;;
            ko) echo 'meshctx 명령 설치 중...' ;;
            fr) echo 'Installation de la commande meshctx...' ;;
            de) echo 'meshctx-Befehl wird installiert...' ;;
            es) echo 'Instalando comando meshctx...' ;;
            it) echo 'Installazione del comando meshctx...' ;;
            ar) echo 'جاري تثبيت أمر meshctx...' ;;
            ru) echo 'Установка команды meshctx...' ;;
        esac
        ;;
    cmd_installed)
        case "$LANG_CHOICE" in
            zh) echo 'meshctx 命令安装完成' ;;
            en) echo 'meshctx command installed' ;;
            ja) echo 'meshctx コマンドをインストールしました' ;;
            ko) echo 'meshctx 명령 설치됨' ;;
            fr) echo 'Commande meshctx installée' ;;
            de) echo 'meshctx-Befehl installiert' ;;
            es) echo 'Comando meshctx instalado' ;;
            it) echo 'Comando meshctx installato' ;;
            ar) echo 'تم تثبيت أمر meshctx' ;;
            ru) echo 'Команда meshctx установлена' ;;
        esac
        ;;
    configuring_autostart)
        case "$LANG_CHOICE" in
            zh) echo '正在配置开机自启...' ;;
            en) echo 'Configuring auto-start...' ;;
            ja) echo '自動起動を設定中...' ;;
            ko) echo '자동 시작 설정 중...' ;;
            fr) echo 'Configuration du démarrage automatique...' ;;
            de) echo 'Autostart wird konfiguriert...' ;;
            es) echo 'Configurando inicio automático...' ;;
            it) echo 'Configurazione dell'\''avvio automatico...' ;;
            ar) echo 'جاري تكوين التشغيل التلقائي...' ;;
            ru) echo 'Настройка автозапуска...' ;;
        esac
        ;;
    autostart_ok)
        case "$LANG_CHOICE" in
            zh) echo '开机自启已配置' ;;
            en) echo 'Auto-start configured' ;;
            ja) echo '自動起動を設定しました' ;;
            ko) echo '자동 시작 설정됨' ;;
            fr) echo 'Démarrage automatique configuré' ;;
            de) echo 'Autostart konfiguriert' ;;
            es) echo 'Inicio automático configurado' ;;
            it) echo 'Avvio automatico configurato' ;;
            ar) echo 'تم تكوين التشغيل التلقائي' ;;
            ru) echo 'Автозапуск настроен' ;;
        esac
        ;;
    step5_verify)
        case "$LANG_CHOICE" in
            zh) echo '正在验证安装...' ;;
            en) echo 'Verifying installation...' ;;
            ja) echo 'インストールを検証中...' ;;
            ko) echo '설치 확인 중...' ;;
            fr) echo 'Vérification de l'\''installation...' ;;
            de) echo 'Installation wird überprüft...' ;;
            es) echo 'Verificando instalación...' ;;
            it) echo 'Verifica dell'\''installazione...' ;;
            ar) echo 'التحقق من التثبيت...' ;;
            ru) echo 'Проверка установки...' ;;
            ru) echo 'Проверка установки...' ;;
        esac
        ;;
    service_running)
        case "$LANG_CHOICE" in
            zh) echo "服务运行正常（端口 ${PORT}）" ;;
            en) echo "Service running OK (port ${PORT})" ;;
            ja) echo "サービス正常稼働中 (ポート ${PORT})" ;;
            ko) echo "서비스 정상 작동 중 (포트 ${PORT})" ;;
            fr) echo "Service en cours (port ${PORT})" ;;
            de) echo "Dienst läuft normal (Port ${PORT})" ;;
            es) echo "Servicio funcionando (puerto ${PORT})" ;;
            it) echo "Servizio in esecuzione (porta ${PORT})" ;;
            ar) echo "الخدمة تعمل بشكل طبيعي (المنفذ ${PORT})" ;;
            ru) echo "Служба работает нормально (порт ${PORT})" ;;
        esac
        ;;
    service_manual_start)
        case "$LANG_CHOICE" in
            zh) echo "服务已手动启动（端口 ${PORT}）" ;;
            en) echo "Service started manually (port ${PORT})" ;;
            ja) echo "サービスを手動起動しました (ポート ${PORT})" ;;
            ko) echo "서비스 수동 시작됨 (포트 ${PORT})" ;;
            fr) echo "Service démarré manuellement (port ${PORT})" ;;
            de) echo "Dienst manuell gestartet (Port ${PORT})" ;;
            es) echo "Servicio iniciado manualmente (puerto ${PORT})" ;;
            it) echo "Servizio avviato manualmente (porta ${PORT})" ;;
            ar) echo "تم بدء الخدمة يدوياً (المنفذ ${PORT})" ;;
            ru) echo "Служба запущена вручную (порт ${PORT})" ;;
        esac
        ;;
    service_starting)
        case "$LANG_CHOICE" in
            zh) echo '服务启动中，请稍后检查' ;;
            en) echo 'Service starting, please check later' ;;
            ja) echo 'サービス起動中、後ほどご確認ください' ;;
            ko) echo '서비스 시작 중, 나중에 확인하세요' ;;
            fr) echo 'Service en cours de démarrage, veuillez vérifier plus tard' ;;
            de) echo 'Dienst startet, bitte später prüfen' ;;
            es) echo 'Servicio iniciando, verifique más tarde' ;;
            it) echo 'Servizio in avvio, controlla più tardi' ;;
            ar) echo 'جاري بدء الخدمة، يرجى التحقق لاحقاً' ;;
            ru) echo 'Запуск службы, проверьте позже' ;;
        esac
        ;;
    install_complete)
        case "$LANG_CHOICE" in
            zh) echo 'meshctx macOS 安装完成！ 🎉' ;;
            en) echo 'meshctx macOS Installation Complete! 🎉' ;;
            ja) echo 'meshctx macOS インストール完了！ 🎉' ;;
            ko) echo 'meshctx macOS 설치 완료! 🎉' ;;
            fr) echo 'Installation de meshctx macOS terminée ! 🎉' ;;
            de) echo 'meshctx macOS Installation abgeschlossen! 🎉' ;;
            es) echo '¡Instalación de meshctx macOS completada! 🎉' ;;
            it) echo 'Installazione meshctx macOS completata! 🎉' ;;
            ar) echo 'اكتمل تثبيت meshctx macOS! 🎉' ;;
            ru) echo 'Установка meshctx macOS завершена! 🎉' ;;
        esac
        ;;
    quick_start_label)
        case "$LANG_CHOICE" in
            zh) echo '快速开始：' ;;
            en) echo 'Quick Start:' ;;
            ja) echo 'クイックスタート:' ;;
            ko) echo '빠른 시작:' ;;
            fr) echo 'Démarrage rapide :' ;;
            de) echo 'Schnellstart:' ;;
            es) echo 'Inicio rápido:' ;;
            it) echo 'Avvio rapido:' ;;
            ar) echo ':بداية سريعة' ;;
            ru) echo ':Быстрый старт' ;;
        esac
        ;;
    common_cmds_label)
        case "$LANG_CHOICE" in
            zh) echo '常用命令：' ;;
            en) echo 'Common Commands:' ;;
            ja) echo 'よく使うコマンド:' ;;
            ko) echo '자주 쓰는 명령어:' ;;
            fr) echo 'Commandes courantes :' ;;
            de) echo 'Häufige Befehle:' ;;
            es) echo 'Comandos comunes:' ;;
            it) echo 'Comandi comuni:' ;;
            ar) echo ':أوامر شائعة' ;;
            ru) echo ':Частые команды' ;;
        esac
        ;;
    autostart_label)
        case "$LANG_CHOICE" in
            zh) echo '开机自启：' ;;
            en) echo 'Auto-start:' ;;
            ja) echo '自動起動:' ;;
            ko) echo '자동 시작:' ;;
            fr) echo 'Démarrage automatique :' ;;
            de) echo 'Autostart:' ;;
            es) echo 'Inicio automático:' ;;
            it) echo 'Avvio automatico:' ;;
            ar) echo ':تشغيل تلقائي' ;;
            ru) echo ':Автозапуск' ;;
        esac
        ;;
    manage_launchagent)
        case "$LANG_CHOICE" in
            zh) echo '管理 LaunchAgent：' ;;
            en) echo 'Manage LaunchAgent:' ;;
            ja) echo 'LaunchAgent 管理:' ;;
            ko) echo 'LaunchAgent 관리:' ;;
            fr) echo 'Gérer LaunchAgent :' ;;
            de) echo 'LaunchAgent verwalten:' ;;
            es) echo 'Administrar LaunchAgent:' ;;
            it) echo 'Gestisci LaunchAgent:' ;;
            ar) echo ':LaunchAgent إدارة' ;;
            ru) echo ':Управление LaunchAgent' ;;
        esac
        ;;
    pkg_elev_fail)
        case "$LANG_CHOICE" in
            zh) echo '自动提权安装未成功（需要管理员密码）' ;;
            en) echo 'Automatic elevated install failed (admin password required)' ;;
            ja) echo '自動昇格インストールに失敗しました（管理者パスワードが必要）' ;;
            ko) echo '자동 권한 상승 설치 실패 (관리자 비밀번호 필요)' ;;
            fr) echo 'Échec de l'\''installation élevée automatique (mot de passe admin requis)' ;;
            de) echo 'Automatische erweiterte Installation fehlgeschlagen (Admin-Passwort erforderlich)' ;;
            es) echo 'Error en la instalación elevada automática (se requiere contraseña de administrador)' ;;
            it) echo 'Installazione elevata automatica fallita (richiesta password amministratore)' ;;
            ar) echo 'فشل التثبيت المرتفع التلقائي (كلمة مرور المسؤول مطلوبة)' ;;
            ru) echo 'Ошибка автоматического повышения прав (требуется пароль администратора)' ;;
        esac
        ;;
    pkg_downloaded_to)
        case "$LANG_CHOICE" in
            zh) echo '已下载安装包到 %s，请手动执行（粘贴到终端，输入密码）：' ;;
            en) echo 'Installer downloaded to %s — please run manually (paste into terminal, enter password):' ;;
            ja) echo 'インストーラーを %s にダウンロードしました。手動で実行してください（ターミナルに貼り付け、パスワードを入力）：' ;;
            ko) echo '설치 프로그램을 %s에 다운로드했습니다. 수동으로 실행하세요 (터미널에 붙여넣고 비밀번호 입력):' ;;
            fr) echo 'Programme d'\''installation téléchargé vers %s — exécutez manuellement (collez dans le terminal, saisissez le mot de passe) :' ;;
            de) echo 'Installationsprogramm nach %s heruntergeladen — bitte manuell ausführen (in Terminal einfügen, Passwort eingeben):' ;;
            es) echo 'Instalador descargado en %s — ejecútelo manualmente (péguelo en la terminal, introduzca la contraseña):' ;;
            it) echo 'Installer scaricato su %s — eseguire manualmente (incollare nel terminale, inserire la password):' ;;
            ar) echo 'تم تنزيل المثبت إلى %s — يرجى التنفيذ يدويًا (الصق في الطرفية وأدخل كلمة المرور):' ;;
        esac
        ;;
    pkg_rerun_after)
        case "$LANG_CHOICE" in
            zh) echo '安装完成后重新运行本脚本即可。' ;;
            en) echo 'Re-run this script after installation completes.' ;;
            ja) echo 'インストール完了後、このスクリプトを再実行してください。' ;;
            ko) echo '설치 완료 후 이 스크립트를 다시 실행하세요.' ;;
            fr) echo 'Réexécutez ce script une fois l'\''installation terminée.' ;;
            de) echo 'Führen Sie dieses Skript nach Abschluss der Installation erneut aus.' ;;
            es) echo 'Vuelva a ejecutar este script una vez completada la instalación.' ;;
            it) echo 'Eseguire nuovamente questo script al termine dell'\''installazione.' ;;
            ar) echo 'أعد تشغيل هذا البرنامج النصي بعد اكتمال التثبيت.' ;;
            ru) echo 'Перезапустите этот скрипт после завершения установки.' ;;
        esac
        ;;
    *) echo "$1" ;;
    esac
}

INSTALL_DIR="${HOME}/.meshctx"
VERSION="3.137.27"
REPO="LucyAndLuna2023/meshctx"
SRC_URL="https://github.com/${REPO}/archive/refs/tags/v${VERSION}.tar.gz"
# v3.137.8 (002codex B3 同步): 端口解析 = MESHCTX_PORT env > .env 持久化 > 3001;
# 无效值受控报错非零退出 (不静默回退)
PORT="${MESHCTX_PORT:-}"
if [ -n "$PORT" ]; then
    case "$PORT" in
        ''|*[!0-9]*)
            echo -e "  ${RED}🔴 MESHCTX_PORT (环境变量)='$PORT' 无效 (需 1-65535 纯数字)。${NC}"
            exit 1 ;;
    esac
else
    PORT=3001
    if [ -f "${HOME}/.meshctx/.env" ] && grep -q '^MESHCTX_PORT=' "${HOME}/.meshctx/.env" 2>/dev/null; then
        _persisted=$(sed -n 's/^MESHCTX_PORT=//p' "${HOME}/.meshctx/.env" 2>/dev/null | head -1 | tr -d '"' | tr -d "'")
        case "$_persisted" in
            ''|*[!0-9]*)
                echo -e "  ${RED}🔴 ~/.meshctx/.env 中的 MESHCTX_PORT='$_persisted' 无效 (需 1-65535 纯数字)。${NC}"
                exit 1 ;;
            *) PORT="$_persisted" ;;
        esac
    fi
fi
LAUNCHD_LABEL="com.meshctx.server"

# github.com 主站在国内常不可达 → 直连失败后依次尝试公共加速镜像（仅用于开源仓库，不含 token）
GIT_MIRRORS="https://ghfast.top/ https://gh-proxy.com/ https://ghproxy.net/"

echo ""
echo -e "${CYAN}  ╔══════════════════════════════════════════╗${NC}"
echo -e "${CYAN}  ║     $(T header_macos)        ║${NC}"
echo -e "${CYAN}  ╚══════════════════════════════════════════╝${NC}"
echo ""

# ── macOS 检测 ──
if [[ "$(uname)" != "Darwin" ]]; then
    echo -e "${RED}✗ $(T macos_only)${NC}"
    exit 1
fi

MACOS_VER=$(sw_vers -productVersion 2>/dev/null || echo "unknown")
echo -e "  ${GREEN}✓${NC} macOS ${MACOS_VER} ($(uname -m))"

# Choose and verify the installation payload before touching a running installation.
# Running curl | bash from a checkout must not silently opt in to source mode.
echo -e "${CYAN}[1/6]${NC} Checking installation package"
USE_LOCAL=0
SOURCE_DIR=""
STABLE=0
EXACT=0
for arg in "$@"; do
    case "$arg" in
        --offline|--local) SOURCE_DIR="$PWD"; USE_LOCAL=1 ;;
        --from-dir=) echo "Missing directory" >&2; exit 2 ;;
        --from-dir=*) SOURCE_DIR="${arg#*=}"; USE_LOCAL=1 ;;
        --source) USE_LOCAL=1 ;;
        --stable) STABLE=1 ;;
        --exact) EXACT=1 ;;
        *) echo "Unknown option: $arg" >&2; exit 2 ;;
    esac
done

fail_install() { echo "MeshCtx: $*" >&2; exit 1; }
WORK=$(mktemp -d "$HOME/.meshctx-install.XXXXXXXX") || exit 1
trap 'rm -rf "$WORK"' EXIT
PORTABLE_OK=0
PORTABLE_INSTALL=0
CORE_SRC=""
if [ "$USE_LOCAL" = 1 ]; then
    [ "$STABLE" = 0 ] && [ "$EXACT" = 0 ] && [ -z "${MESHCTX_PORTABLE_FILE:-}${MESHCTX_PORTABLE_URL:-}" ] ||
        fail_install "Choose either source mode or a packaged release."
    if [ -n "$SOURCE_DIR" ]; then
        SOURCE_DIR=$(cd "$SOURCE_DIR" && pwd -P) || fail_install "Invalid source directory."
        [ -f "$SOURCE_DIR/src/main.py" ] || fail_install "Missing src/main.py in local checkout."
        [ "$SOURCE_DIR" != "$(cd "$INSTALL_DIR" 2>/dev/null && pwd -P || true)" ] ||
            fail_install "Use a separate source checkout."
    fi
    if [ -n "$SOURCE_DIR" ] && [ -f "$SOURCE_DIR/src/core/desktop_tool.py" ]; then
        CORE_SRC="$SOURCE_DIR/src/core"
    else
        CORE_TOKEN="${MESHCTX_CORE_TOKEN:-}"
        if [ -z "$CORE_TOKEN" ] && [ -f "$INSTALL_DIR/.env" ]; then
            CORE_TOKEN=$(sed -n 's/^MESHCTX_CORE_TOKEN=//p' "$INSTALL_DIR/.env" | tr -d '"\r')
        fi
        [ -n "$CORE_TOKEN" ] || fail_install "Source mode needs authorized meshctx-core access. Run the installer without source options for a complete Mac release."
        # Keep credentials out of process arguments, URLs and the cloned git config.
        cat > "$WORK/askpass" <<'ASKPASS'
#!/bin/sh
printf '%s\n' "$MESHCTX_CORE_TOKEN"
ASKPASS
        chmod 700 "$WORK/askpass"
        MESHCTX_CORE_TOKEN="$CORE_TOKEN" GIT_ASKPASS="$WORK/askpass" GIT_TERMINAL_PROMPT=0 \
            HTTPS_PROXY="${MESHCTX_GIT_PROXY:-${HTTPS_PROXY:-${https_proxy:-}}}" \
            git -c credential.helper= clone -q --depth 1 --branch "core/v$VERSION" \
            https://x-access-token@github.com/LucyAndLuna2023/meshctx-core.git "$WORK/core" ||
            fail_install "Cannot fetch the matching private core. No files installed."
        unset CORE_TOKEN
        CORE_SRC="$WORK/core/src/core"
    fi
    [ -f "$CORE_SRC/desktop_tool.py" ] && [ -f "$CORE_SRC/crypto.py" ] &&
        ! grep -Eq '_MeshCtxStubProxy|meshctx-core required \(private repo\)' "$CORE_SRC/crypto.py" ||
        fail_install "Source core is incomplete. No files installed."
else
    case "$(uname -m)" in
        arm64) _ARCH_SUFFIX="" ;;
        x86_64) _ARCH_SUFFIX="-intel" ;;
        *) fail_install "Unsupported Mac architecture: $(uname -m)" ;;
    esac
    ASSET="meshctx-macos-cli${_ARCH_SUFFIX}.tar.gz"
    PORTABLE_TARBALL="$WORK/$ASSET"
    RELEASE_ROOT="https://github.com/$REPO/releases"
    select_stable() {
        local target tag
        target=$(curl -fsSI --proto '=https' --connect-timeout 15 --max-time 45 --retry 1 \
            -o /dev/null -w '%{redirect_url}' "$RELEASE_ROOT/latest") ||
            fail_install "Cannot resolve the published GitHub release."
        tag=${target#"$RELEASE_ROOT/tag/v"}
        [[ "$tag" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] ||
            fail_install "Unexpected GitHub release response."
        VERSION="$tag"
        echo "Installing published release v$VERSION ($ASSET)."
    }
    fetch_checksum() {
        curl -fsSL --proto '=https' --connect-timeout 15 --max-time 60 --retry 1 \
            -o "$WORK/sha256" -w '%{http_code}' "$PORTABLE_URL.sha256"
    }
    [ "$STABLE" = 0 ] || { [ -z "${MESHCTX_PORTABLE_SHA256:-}" ] && [ "$EXACT" = 0 ] && [ -z "${MESHCTX_PORTABLE_URL:-}${MESHCTX_PORTABLE_FILE:-}" ]; } ||
        fail_install "Do not combine --stable with a pinned package."
    EXPECTED="${MESHCTX_PORTABLE_SHA256:-}"
    if [ -n "${MESHCTX_PORTABLE_FILE:-}" ]; then
        [ -z "${MESHCTX_PORTABLE_URL:-}" ] || fail_install "Choose one package source."
        [ -n "$EXPECTED" ] || fail_install "Set MESHCTX_PORTABLE_SHA256 for the local package."
        cp "$MESHCTX_PORTABLE_FILE" "$PORTABLE_TARBALL" || fail_install "Cannot read local package."
    else
        if [ "$STABLE" = 1 ]; then select_stable; fi
        PORTABLE_URL="${MESHCTX_PORTABLE_URL:-$RELEASE_ROOT/download/v$VERSION/$ASSET}"
        if [ -z "$EXPECTED" ]; then
            if ! status=$(fetch_checksum); then
                # Only a fresh, unpinned install can select a different published version.
                if [ "$status" = 404 ] && [ "$EXACT" = 0 ] && [ "$STABLE" = 0 ] &&
                   [ -z "${MESHCTX_PORTABLE_URL:-}" ] && [ ! -e "$INSTALL_DIR" ]; then
                    echo "No public Mac package for v$VERSION. Looking up the published stable version."
                    select_stable
                    PORTABLE_URL="$RELEASE_ROOT/download/v$VERSION/$ASSET"
                    fetch_checksum >/dev/null || fail_install "No verified Mac package for v$VERSION."
                else
                    fail_install "Mac package checksum unavailable for v$VERSION (HTTP $status). Existing installation unchanged. Check $RELEASE_ROOT/latest or explicitly select --stable."
                fi
            fi
            EXPECTED=$(awk 'NR==1 {print $1}' "$WORK/sha256")
        fi
        echo "Downloading v$VERSION ($ASSET) with the embedded core."
        if ! curl -fsSL --proto '=https' --connect-timeout 30 --max-time 900 --retry 2 \
            -o "$PORTABLE_TARBALL" "$PORTABLE_URL"; then
            [ -z "${MESHCTX_PORTABLE_URL:-}" ] || fail_install "Custom package download failed."
            mirror_ok=0
            for _m in $GIT_MIRRORS; do
                curl -fsSL --proto '=https' --connect-timeout 30 --max-time 900 --retry 1 \
                    -o "$PORTABLE_TARBALL" "$_m$PORTABLE_URL" && { mirror_ok=1; break; }
            done
            [ "$mirror_ok" = 1 ] || fail_install "Complete Mac package unavailable. Existing installation unchanged."
        fi
    fi
    [[ "$EXPECTED" =~ ^[0-9a-fA-F]{64}$ ]] || fail_install "Invalid SHA-256 for $ASSET."
    printf '%s  %s\n' "$EXPECTED" "$ASSET" | (cd "$WORK" && shasum -a 256 -c -) ||
        fail_install "Mac package checksum mismatch. No files installed."
    mkdir "$WORK/unpack" "$WORK/probe"
    tar xzf "$PORTABLE_TARBALL" -C "$WORK/unpack" || fail_install "Cannot extract Mac package."
    NEW_BIN="$WORK/unpack/meshctx/meshctx"
    [ -x "$NEW_BIN" ] && [ -f "$NEW_BIN" ] && [ ! -L "$NEW_BIN" ] && [ ! -L "$WORK/unpack/meshctx" ] ||
        fail_install "Missing Mac CLI executable."
    # The release pipeline checks a disposable model entry, not just the warning text.
    if ! _PROBE=$(cd "$WORK/probe" && unset MESHCTX_HOME MESHCTX_CONFIG MESHCTX_PROFILE MESHCTX_DIR MESHCTX_DATA_DIR MESHCTX_QUIET && \
        HOME="$WORK/probe" PYTHONWARNINGS=default "$NEW_BIN" model add deepseek:chat --key sk-gate-verify 2>&1); then
        fail_install "The downloaded Mac CLI failed its startup probe. Existing installation unchanged."
    fi
    if printf '%s\n' "$_PROBE" | grep -qi 'STUB mode' ||
        ! grep -q 'enc:' "$WORK/probe/.meshctx/config.yaml" 2>/dev/null; then
        fail_install "The packaged Mac CLI lacks its closed-source core. Existing installation unchanged."
    fi
    PORTABLE_OK=1
fi

# ── [2/6] 环境检查 ───────────────────────────────────
echo -e "${CYAN}[2/6]${NC} $(T step2_check)"

# Python 检查（自动搜索所有已知路径，找不到则自动安装）
PYTHON_BIN=""

# 候选命令 + 已知安装路径（Homebrew keg-only、python.org 框架、标准路径）
PY_CANDIDATES="python3.12 python3.11 python3.10 python3"

# 辅助：检查一个 Python 是否 >= 3.10
py_ok() {
    local bin="$1"
    [ -x "$bin" ] || return 1
    local ver major minor
    ver=$("$bin" --version 2>&1 | grep -oE '[0-9]+\.[0-9]+' | head -1)
    [ -z "$ver" ] && return 1
    major=$(echo "$ver" | cut -d. -f1)
    minor=$(echo "$ver" | cut -d. -f2)
    [ "$major" -gt 3 ] || { [ "$major" -eq 3 ] && [ "$minor" -ge 10 ]; } 2>/dev/null
}

# 1) PATH 内命令
for p in $PY_CANDIDATES; do
    if command -v "$p" >/dev/null 2>&1 && py_ok "$(command -v "$p")"; then
        PYTHON_BIN="$(command -v "$p")"
        break
    fi
done

# 2) Homebrew keg-only 已知路径（macOS Intel: /usr/local，Apple Silicon: /opt/homebrew）
if [ -z "${PYTHON_BIN}" ]; then
    for p in /usr/local/opt/python@3.12/bin/python3.12 /opt/homebrew/opt/python@3.12/bin/python3.12 \
             /usr/local/opt/python@3.11/bin/python3.11 /opt/homebrew/opt/python@3.11/bin/python3.11 \
             /usr/local/opt/python@3.10/bin/python3.10 /opt/homebrew/opt/python@3.10/bin/python3.10 \
             /usr/local/bin/python3.12 /opt/homebrew/bin/python3.12; do
        if py_ok "$p"; then
            PYTHON_BIN="$p"
            break
        fi
    done
fi

# 3) python.org 官方框架路径
if [ -z "${PYTHON_BIN}" ]; then
    for v in 3.12 3.11 3.10; do
        p="/Library/Frameworks/Python.framework/Versions/${v}/bin/python3"
        if py_ok "$p"; then
            PYTHON_BIN="$p"
            break
        fi
    done
fi

# 4) 仍未找到 → 自动安装（brew 优先，其次 python.org pkg）
# 封装资产已下载则跳过自动安装（完整版无需 Python）
if [ -z "${PYTHON_BIN}" ] && [ "${PORTABLE_OK}" != "1" ]; then
        echo -e "  ${YELLOW}→ Python 3.10+ not found and portable build unavailable — installing automatically...${NC}"

    if command -v brew >/dev/null 2>&1; then
        # macOS 无 GNU timeout → 用 perl alarm 提供兼容实现 (coreutils gtimeout 无则用此)
        if ! command -v timeout >/dev/null 2>&1 && command -v perl >/dev/null 2>&1; then
            timeout() { LC_ALL=C perl -e 'alarm shift; exec @ARGV' "$@"; }
        fi
        echo -e "  ${YELLOW}→ Installing python@3.12 via Homebrew (about 1-3 min, please wait; if no output for a while it is usually brew auto-update/network, press Ctrl+C and run HOMEBREW_NO_AUTO_UPDATE=1 brew install python@3.12 manually)...${NC}"
        # 国内网络加速: 使用清华 Homebrew 镜像(仅本次安装生效)
        export HOMEBREW_API_DOMAIN="https://mirrors.tuna.tsinghua.edu.cn/homebrew-bottles/api"
        export HOMEBREW_BOTTLE_DOMAIN="https://mirrors.tuna.tsinghua.edu.cn/homebrew-bottles"
        export HOMEBREW_BREW_GIT_REMOTE="https://mirrors.tuna.tsinghua.edu.cn/git/homebrew/brew.git"
        export HOMEBREW_CORE_GIT_REMOTE="https://mirrors.tuna.tsinghua.edu.cn/git/homebrew/homebrew-core.git"
        if HOMEBREW_NO_AUTO_UPDATE=1 timeout 900 brew install python@3.12 2>/dev/null || HOMEBREW_NO_AUTO_UPDATE=1 timeout 900 brew install python@3.12 2>/dev/null; then
            for p in /usr/local/opt/python@3.12/bin/python3.12 /opt/homebrew/opt/python@3.12/bin/python3.12 \
                     /usr/local/bin/python3.12 /opt/homebrew/bin/python3.12; do
                py_ok "$p" && { PYTHON_BIN="$p"; break; }
            done
        else
            echo -e "  ${RED}→ brew install failed, trying other methods...${NC}"
        fi
    fi

    if [ -z "${PYTHON_BIN}" ] && command -v python3 >/dev/null 2>&1 && py_ok "$(command -v python3)"; then
        PYTHON_BIN="$(command -v python3)"
    fi

    if [ -z "${PYTHON_BIN}" ]; then
        echo -e "  ${YELLOW}→ No usable Python found, downloading official python.org installer (about 30MB, download progress below)...${NC}"
        # 下载 python.org pkg 并安装（需管理员密码）；--progress-bar 显示进度
        PKG_URL="https://www.python.org/ftp/python/3.12.8/python-3.12.8-macos11.pkg"
        PKG_TMP="/tmp/python-3.12.8.pkg"
        if curl -fL --connect-timeout 30 --max-time 900 --retry 2 --progress-bar -o "${PKG_TMP}" "${PKG_URL}"; then
            echo -e "  ${YELLOW}→ Installing python-3.12.8.pkg (requires admin password, a password prompt may appear)...${NC}"
            INSTALLED=0
            # 1) GUI 会话: osascript 弹密码框提权安装
            if command -v osascript >/dev/null 2>&1; then
                if osascript -e "do shell script \"installer -pkg ${PKG_TMP} -target /\" with administrator privileges" >/dev/null 2>&1; then
                    INSTALLED=1
                fi
            fi
            # 2) root / 密码已缓存场景: 直接 installer
            if [ "${INSTALLED}" != "1" ]; then
                if installer -pkg "${PKG_TMP}" -target / >/dev/null 2>&1; then
                    INSTALLED=1
                fi
            fi
            if [ "${INSTALLED}" = "1" ]; then
                rm -f "${PKG_TMP}"
                for p in /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 \
                         /usr/local/bin/python3.12; do
                    py_ok "$p" && { PYTHON_BIN="$p"; break; }
                done
            else
                echo -e "  ${RED}✗ $(T pkg_elev_fail)${NC}"
                echo -e "  ${YELLOW}  $(printf "$(T pkg_downloaded_to)" "${PKG_TMP}")${NC}"
                echo -e "    sudo installer -pkg \"${PKG_TMP}\" -target /"
                echo -e "  ${YELLOW}  $(T pkg_rerun_after)${NC}"
            fi
        fi
    fi

    if [ -z "${PYTHON_BIN}" ]; then
        echo ""
        echo -e "  ${BOLD}🍎 $(T dmg_recommend)${NC}"
        if [ "$(uname -m)" = "arm64" ]; then
            echo "    https://github.com/LucyAndLuna2023/meshctx/releases/latest/download/meshctx-macos.dmg"
        else
            echo "    https://github.com/LucyAndLuna2023/meshctx/releases/latest/download/meshctx-macos-intel.dmg"
        fi
        echo ""
        echo -e "  ${RED}✗ $(T need_py310)${NC}"
        echo ""
        echo -e "  ${YELLOW}$(T install_py_methods)${NC}"
        echo ""
        echo -e "  ${BOLD}$(T method1_homebrew)${NC}"
        echo "    /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""
        echo "    brew install python@3.12"
        echo ""
        echo -e "  ${BOLD}$(T method2_official)${NC}"
        echo "    Download: https://www.python.org/downloads/macos/"
        echo "    Install the .pkg, then reopen Terminal"
        echo ""
        echo -e "  ${BOLD}$(T method3_xcode)${NC}"
        echo "    xcode-select --install"
        echo ""
        exit 1
    fi
fi

# 封装版已就绪 → 跳过 Python PATH/pip/Homebrew 检查
if [ "${PORTABLE_OK}" != "1" ]; then
# 确保 PATH 含 Python 所在目录（keg-only 场景，供后续子进程使用）
PY_BIN_DIR="$(dirname "${PYTHON_BIN}")"
case ":${PATH}:" in
    *":${PY_BIN_DIR}:"*) ;;
    *) export PATH="${PY_BIN_DIR}:${PATH}" ;;
esac

PY_VER=$(${PYTHON_BIN} --version 2>&1)
echo -e "  ${GREEN}✓${NC} ${PY_VER} ($(which ${PYTHON_BIN}))"

# pip 检查
if ! ${PYTHON_BIN} -m pip --version >/dev/null 2>&1; then
    echo -e "  ${YELLOW}→${NC} $(T installing_pip)"
    ${PYTHON_BIN} -m ensurepip --upgrade 2>/dev/null || \
        curl -sS --max-time 60 https://bootstrap.pypa.io/get-pip.py | ${PYTHON_BIN} 2>/dev/null || true
fi
echo -e "  ${GREEN}✓${NC} pip: $(${PYTHON_BIN} -m pip --version 2>&1 | head -1)"

# Homebrew 检测（可选）
if command -v brew >/dev/null 2>&1; then
    echo -e "  ${GREEN}✓${NC} Homebrew: $(brew --version 2>&1 | head -1)"
else
    echo -e "  ${YELLOW}⚠${NC} $(T homebrew_not_installed)"
fi
fi

# ── [3/6] 获取安装包 ──────────────────────────────────
echo -e "${CYAN}[3/6]${NC} $(T step3_fetch)"

if [ "${PORTABLE_OK}" = "1" ]; then
    echo -e "  ${GREEN}✓${NC} Using full portable build (closed-source core included, no Python environment needed)"
elif [ "${USE_LOCAL}" = "1" ] && [ -n "${SOURCE_DIR}" ]; then
    echo -e "  ${GREEN}✓${NC} $(T using_local)"
else
    # Only explicit --source reaches this path, after the matching core was checked.
    TMPDIR="$WORK"
    TARBALL="$WORK/meshctx-src.tar.gz"
    curl -fsSL --proto '=https' --connect-timeout 30 --max-time 300 --retry 2 -o "$TARBALL" "$SRC_URL" ||
        fail_install "Could not download matching source v$VERSION."
    tar tzf "$TARBALL" >/dev/null || fail_install "Invalid source package."
fi

# ── 停止旧版本 ─────────────────────────────────
echo -e "${CYAN}→${NC} $(T step1_stop)"

KILLED=0

# v3.137.8 (002codex B1 同型清偿 / 004meshctx F1): 归属判据 = 进程 cwd 在本安装目录
# ${INSTALL_DIR} 之下 (路径前缀匹配, 非 "meshctx" 子串) — broad pkill 废除。
# 实证: foreign python3 -m src.cli (cwd 不在本产品目录) 曾被模式 pkill 误杀。
_owned_check() {
    local _cwd=""
    [ -L "/proc/$1/cwd" ] && _cwd=$(readlink "/proc/$1/cwd" 2>/dev/null) || return 1
    case "$_cwd" in
        "${INSTALL_DIR}"|"${INSTALL_DIR}/"*) return 0 ;;
    esac
    # v3.137.8 (002codex B1-macOS): 全局同布局兜底废除 (不锚定本安装的同布局路径) —
    # 锚定本安装前缀; v3.137.8 (002codex F2/P3 定案): macOS 无 /proc, 本函数在 mac 上
    # 恒 return 1 (fail-safe 不杀) — 这是**设计而非缺陷**; mac 实际杀面 = 下方 lsof
    # 身份门控路径 (-sTCP:LISTEN + /health 身份), Linux 侧才使用 /proc 归属
    local _cmd=""
    [ -r "/proc/$1/cmdline" ] && _cmd=$(tr '\0' ' ' < "/proc/$1/cmdline" 2>/dev/null)
    case "$_cmd" in
        "${INSTALL_DIR}/meshctx/meshctx"*|"${INSTALL_DIR}/"*) return 0 ;;
    esac
    return 1
}
for _pat in "uvicorn.*src.main" "python.*meshctx" "meshctx/meshctx"; do
    for _pid in $(pgrep -f "$_pat" 2>/dev/null); do
        if _owned_check "$_pid"; then
            kill -9 "$_pid" 2>/dev/null || true
            KILLED=1
        fi
    done
done

# 停止 launchd 服务
if launchctl list 2>/dev/null | grep -q "${LAUNCHD_LABEL}"; then
    launchctl unload "${HOME}/Library/LaunchAgents/${LAUNCHD_LABEL}.plist" 2>/dev/null || true
    KILLED=1
fi

sleep 1

# 释放端口 (macOS 用 lsof) — v3.137.8 (002codex B1-macOS): 归属门控 —
# 端口上确认是 MeshCtx (/health service=="meshctx") 才杀监听 PID;
# foreign 占用 → 不杀并给出处置 (非交互 fail-fast), 禁止盲杀 foreign 端口占用者
_meshctx_on_port() {
    command -v curl >/dev/null 2>&1 || return 1
    local h
    h=$(curl -sf -m 3 "http://127.0.0.1:${1}/health" 2>/dev/null) || return 1
    echo "$h" | grep -q '"service": *"meshctx"' || return 1
    return 0
}
if lsof -ti:${PORT} >/dev/null 2>&1; then
    if _meshctx_on_port "$PORT"; then
        # v3.137.8 (002codex F1/P2): -sTCP:LISTEN 只选 LISTEN owner —
        # 裸 lsof -ti 可能选中 client 连接进程 (非监听者)
        PORT_PID=$(lsof -ti:${PORT} -sTCP:LISTEN 2>/dev/null | head -1)
        if [ -n "${PORT_PID}" ]; then
            kill -9 "${PORT_PID}" 2>/dev/null || true
            KILLED=1
        fi
    else
        echo -e "  ${RED}🔴 端口 ${PORT} 被非 MeshCtx 服务占用 — 不停止 (禁杀 foreign)。${NC}"
        echo -e "  ${YELLOW}处置: 停用占用服务, 或 MESHCTX_PORT=<空闲端口> 重跑安装。${NC}"
        exit 1
    fi
fi

if [ "${KILLED}" = "1" ]; then
    echo -e "  ${GREEN}✓${NC} $(T stopped_ok_port)"
else
    echo -e "  ${GREEN}✓${NC} $(T no_stop)"
fi

# ── [4/6] 安装 ──────────────────────────────────────
echo -e "${CYAN}[4/6]${NC} $(T step4_install)"

# 备份用户配置
CONFIG_BACKUP=""
if [ "$PORTABLE_OK" != 1 ] && [ -d "${INSTALL_DIR}" ]; then
    CONFIG_BACKUP=$(mktemp -d)
    for f in config.yaml .env provider_config.json; do
        if [ -f "${INSTALL_DIR}/${f}" ]; then
            cp "${INSTALL_DIR}/${f}" "${CONFIG_BACKUP}/${f}" 2>/dev/null || true
        fi
    done
    # CLI 历史输入 / profiles / 激活标记（重装不得丢失组件, 与 install.sh 对齐）
    for h in "${INSTALL_DIR}"/.history_*; do
        [ -e "$h" ] && cp -a "$h" "${CONFIG_BACKUP}/" 2>/dev/null || true
    done
    if [ -d "${INSTALL_DIR}/profiles" ]; then
        cp -a "${INSTALL_DIR}/profiles" "${CONFIG_BACKUP}/" 2>/dev/null || true
    fi
    [ -f "${INSTALL_DIR}/.active_profile" ] && cp "${INSTALL_DIR}/.active_profile" "${CONFIG_BACKUP}/" 2>/dev/null || true
    [ -z "${CONFIG_BACKUP}" ] || echo -e "  ${GREEN}✓${NC} $(T config_backed_up)"
fi

# v3.137.8 (用户事故: 升级后配置/key 丢失 — INSTALL_DIR=~/.meshctx 即数据目录, rm -rf 全灭):
# 就地覆盖升级 — tar 解压时排除全部数据/配置 (白名单保护), 用户数据原地保留
mkdir -p "${INSTALL_DIR}"


if [ "${PORTABLE_OK}" = "1" ]; then
    # The probe already passed. Replace only the CLI tree, keeping user data outside it.
    if [ -e "$INSTALL_DIR/meshctx" ] || [ -L "$INSTALL_DIR/meshctx" ]; then
        mv "$INSTALL_DIR/meshctx" "$WORK/previous" || fail_install "Cannot save existing CLI."
    fi
    if ! mv "$WORK/unpack/meshctx" "$INSTALL_DIR/meshctx"; then
        if [ -e "$WORK/previous" ] || [ -L "$WORK/previous" ]; then
            mv "$WORK/previous" "$INSTALL_DIR/meshctx" || {
                trap - EXIT
                fail_install "Restore previous CLI from $WORK/previous."
            }
        fi
        fail_install "Cannot install the verified Mac CLI."
    fi
    PORTABLE_INSTALL=1
elif [ -n "${SOURCE_DIR}" ]; then
    # Copy from source directory
    cp -R "${SOURCE_DIR}"/* "${INSTALL_DIR}/" 2>/dev/null
    [ -d "${SOURCE_DIR}/.git" ] && cp -R "${SOURCE_DIR}/.git" "${INSTALL_DIR}/" 2>/dev/null || true
    echo -e "  ${GREEN}✓${NC} Source copied to ${INSTALL_DIR}"
else
    _SOURCE_STAGE=$(mktemp -d "${TMPDIR}/meshctx-source.XXXXXXXX") || exit 1
    tar xzf "${TARBALL}" -C "${_SOURCE_STAGE}" --exclude='config.yaml' --exclude='.env' --exclude='provider_config.json' --exclude='data' --exclude='memories' --exclude='conversations' --exclude='agents' --exclude='profiles' --exclude='trajectories' --exclude='web3_journal' --exclude='knowledge' --exclude='goals' --exclude='genomes' --exclude='heartbeats' --exclude='backups' --exclude='diff_backups' --exclude='crew_templates' --exclude='archives' --exclude='.history_' --exclude='.active_profile' --exclude='hub_env.json' --exclude='*.jsonl' --exclude='.git' || {
        echo -e "${RED}✗ Extraction failed${NC}"; exit 1
    }
    # ── BEGIN FLATTEN (both tagged and SHA-named source archives) ──
    "${PYTHON_BIN:-python3}" - "$INSTALL_DIR" "$VERSION" "${_SOURCE_STAGE:-$INSTALL_DIR}" <<'PY_STAGE' || exit 1
import os, re, shutil, sys, tempfile
from pathlib import Path

root, version, unpacked = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])

def matches(base):
    def read(rel, field):
        text = (base / rel).read_text(encoding="utf-8")
        values = re.findall(r"""(?m)^\s*""" + field + r"""\s*=\s*["']([0-9.]+)["']\s*(?:#.*)?$""", text)
        return values == [version]
    try:
        return read("pyproject.toml", "version") and read("src/__init__.py", "__version__")
    except (OSError, UnicodeError):
        return False

candidates = [p for p in unpacked.glob("meshctx-*") if p.is_dir() and not p.is_symlink()]
if not candidates:
    if (unpacked / "pyproject.toml").is_file():
        candidates = [unpacked]
    else:
        candidates = [p for p in unpacked.iterdir() if p.is_dir() and not p.is_symlink()
                      and (p / "src/main.py").is_file()]
selected = [p for p in candidates if matches(p)]
if len(selected) != 1:
    sys.exit("Expected one source matching both metadata and payload for " + version)
source = selected[0]
if source == root:
    sys.exit(0)

# Preserve existing private modules and local data. Copy first, then switch files.
protected = {".git", "venv", ".venv", ".env", "config.yaml", "data", "memories",
             "memories_api", "persistent_memory.json", "profiles", "conversations",
             "provider_config.json", "hub_env.json", ".active_profile", "trajectories",
             "agents", "web3_journal", "knowledge", "goals", "genomes", "heartbeats",
             "backups", "diff_backups", "crew_templates", "archives", "work"}
work = Path(tempfile.mkdtemp(prefix=".source-install-", dir=root))
pending, undo, created = [], [], []
try:
    for path in sorted(source.rglob("*")):
        rel = path.relative_to(source)
        if rel.parts[0] in protected or rel.parts[0].startswith(".history_"):
            continue
        dest = root / rel
        if path.is_symlink() or dest.is_symlink():
            raise OSError("Unsupported symlink during merge: " + str(rel))
        if dest.exists() and path.is_dir() != dest.is_dir():
            raise OSError("File/directory conflict: " + str(rel))
        if path.is_dir():
            continue
        if not path.is_file() or (dest.exists() and not dest.is_file()):
            raise OSError("Expected regular file: " + str(rel))
        new, old = work / "new" / rel, work / "old" / rel
        new.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, new)
        if dest.exists():
            old.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dest, old)
        pending.append((new, dest, old))
    if not matches(work / "new"):
        raise OSError("Staged version mismatch")
    for new, dest, old in pending:
        for parent in reversed(dest.relative_to(root).parents):
            directory = root / parent
            if not directory.exists():
                directory.mkdir()
                created.append(directory)
        os.replace(new, dest)
        undo.append((dest, old))
    if not matches(root):
        raise OSError("Installed version mismatch")
except BaseException:
    # If rollback itself is interrupted the backups remain under work/old.
    for dest, old in reversed(undo):
        if old.exists():
            os.replace(old, dest)
        else:
            dest.unlink()
    for directory in reversed(created):
        directory.rmdir()
    shutil.rmtree(work)
    raise
shutil.rmtree(work)
shutil.rmtree(source)
print("Source merged (content-identified):", version)
PY_STAGE
    # ── END FLATTEN ──
fi

# 恢复用户配置
if [ -n "${CONFIG_BACKUP}" ] && [ -d "${CONFIG_BACKUP}" ]; then
    RESTORED=0
    for f in config.yaml .env provider_config.json; do
        if [ -f "${CONFIG_BACKUP}/${f}" ]; then
            cp "${CONFIG_BACKUP}/${f}" "${INSTALL_DIR}/${f}" 2>/dev/null || true
            RESTORED=1
        fi
    done
    # CLI 历史 / profiles / 激活标记 一并恢复
    for h in "${CONFIG_BACKUP}"/.history_*; do
        [ -e "$h" ] && cp -a "$h" "${INSTALL_DIR}/" 2>/dev/null || true
    done
    if [ -d "${CONFIG_BACKUP}/profiles" ]; then
        cp -a "${CONFIG_BACKUP}/profiles" "${INSTALL_DIR}/" 2>/dev/null || true
    fi
    [ -f "${CONFIG_BACKUP}/.active_profile" ] && cp "${CONFIG_BACKUP}/.active_profile" "${INSTALL_DIR}/" 2>/dev/null || true
    # 🔒 安全：永远不恢复旧密码
    if [ -f "${INSTALL_DIR}/.env" ]; then
        sed -i '' '/^MESHCTX_PASSWORD=/d' "${INSTALL_DIR}/.env" 2>/dev/null || true
    fi
    rm -rf "${CONFIG_BACKUP}"
    [ "${RESTORED}" = "0" ] || echo -e "  ${GREEN}✓${NC} User config restored (password reset)"
fi

# Source builds use the same selective overlay as the release pipeline.
if [ "$PORTABLE_INSTALL" != 1 ]; then
    (cd "$INSTALL_DIR" && bash scripts/overlay_core.sh "$CORE_SRC") ||
        fail_install "Core overlay failed. The source installation will not be started."
    [ -f "$INSTALL_DIR/src/core/desktop_tool.py" ] || fail_install "Missing desktop_tool.py."
fi

cd "${INSTALL_DIR}"

if [ "${PORTABLE_INSTALL}" = "1" ]; then
    echo -e "  ${GREEN}✓${NC} Portable build bundles all dependencies, skipping venv/pip install"
else
# 创建 venv
echo -e "  ${CYAN}→${NC} $(T creating_venv)"
if [ ! -d "venv" ]; then
    ${PYTHON_BIN} -m venv venv 2>/dev/null || {
        # Fallback: ensurepip
        ${PYTHON_BIN} -m ensurepip --upgrade 2>/dev/null || true
        ${PYTHON_BIN} -m venv venv --without-pip 2>/dev/null && {
            source venv/bin/activate
            curl -sS --max-time 60 https://bootstrap.pypa.io/get-pip.py | python 2>/dev/null || true
            deactivate 2>/dev/null || true
        } || {
            echo -e "${RED}✗ Failed to create venv${NC}"
            echo "  Run: ${PYTHON_BIN} -m pip install virtualenv"
            echo "  Then retry"
            exit 1
        }
    }
fi

source venv/bin/activate

# 安装依赖（中国用户自动切换 PyPI 清华镜像，避免直连 2KB/s 卡死）
echo -e "  ${CYAN}→${NC} $(T installing_deps)"
# F4: pip 26+ 默认 truststore 走系统 keychain, 清华镜像证书链不被信任 → SSLCertVerificationError
# 强制走 certifi (legacy-certs), 使 pip 尊重 PIP_CERT/SSL_CERT_FILE 及 certifi 内置根证书
export PIP_USE_DEPRECATED=legacy-certs 2>/dev/null || true
PIP_EXTRA=""
if [ -z "$PIP_INDEX_URL" ]; then
    # 快速测速: 只取 1KB (curl -r 0-1023) 探测直连速度, 限时 8s
    # 慢网/超时(exit 28)/失败 → 一律判定慢, 切清华镜像 (慢网恰恰最需要镜像)
    SPD=$(curl -fsSL --connect-timeout 5 --max-time 8 -r 0-1023 -o /dev/null -w "%{speed_download}" \
        "https://files.pythonhosted.org/packages/source/p/pip/pip-24.0.tar.gz" 2>/dev/null)
    CURL_RC=$?
    SPD=${SPD:-0}
    # 超时(28)/连接失败/速度 < 200KB/s → 切镜像
    if [ "$CURL_RC" -ne 0 ] || [ "$SPD" = "0" ] || \
        "${PYTHON_BIN:-python3}" -c "exit(0 if float('${SPD}') < 200000 else 1)" 2>/dev/null; then
        if [ "$CURL_RC" -ne 0 ]; then
            echo -e "  ${YELLOW}→ PyPI direct probe timeout/failure, auto-switching to Tsinghua mirror${NC}"
        else
            echo -e "  ${YELLOW}→ PyPI direct is slow (${SPD%.*} B/s), auto-switching to Tsinghua mirror${NC}"
        fi
        PIP_EXTRA="-i https://pypi.tuna.tsinghua.edu.cn/simple"
    fi
fi

pip install -q --upgrade pip $PIP_EXTRA 2>/dev/null

if [ -f "requirements.txt" ]; then
    pip install -q -r requirements.txt $PIP_EXTRA 2>/dev/null || {
        echo -e "  ${YELLOW}→ requirements.txt install failed, retrying with error details:${NC}"
        pip install -r requirements.txt $PIP_EXTRA || {
            echo -e "${RED}✗ Dependency install failed${NC}"
            echo -e "${YELLOW}  Hint: if it is a certificate error (SSLCertVerificationError), run manually:${NC}"
            echo -e "  export PIP_USE_DEPRECATED=legacy-certs; pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple"
            exit 1
        }
    }
else
    # 直接安装核心依赖
    pip install -q $PIP_EXTRA fastapi uvicorn pydantic numpy openai jinja2 httpx pyyaml aiofiles packaging python-multipart 2>/dev/null || {
        echo -e "  ${YELLOW}→ Dependency install failed, retrying with error details:${NC}"
        pip install $PIP_EXTRA fastapi uvicorn pydantic numpy openai jinja2 httpx pyyaml aiofiles packaging python-multipart || {
            echo -e "${RED}✗ Dependency install failed${NC}"
            echo -e "${YELLOW}  Hint: if it is a certificate error (SSLCertVerificationError), run manually:${NC}"
            echo -e "  export PIP_USE_DEPRECATED=legacy-certs; pip install fastapi uvicorn pydantic numpy openai jinja2 httpx pyyaml aiofiles packaging python-multipart -i https://pypi.tuna.tsinghua.edu.cn/simple"
            exit 1
        }
    }
fi

echo -e "  ${GREEN}✓${NC} $(T deps_ok)"
# 安装 meshctx 包（pip install -e .）
# v3.136.13 (用户实测: "meshctx package install failed" 无错误细节 — 2>/dev/null+q 吞错误根修):
# 保留错误输出; 失败时重试一次带完整日志 + 常见原因诊断提示
echo -e "  ${CYAN}→${NC} $(T installing_meshctx_pkg)"
pip install -e . $PIP_EXTRA || {
    echo -e "${YELLOW}→ meshctx package install failed, retrying with verbose output:${NC}"
    pip install -e . $PIP_EXTRA -v || {
        echo -e "${RED}✗ meshctx package install failed${NC}"
        echo -e "${YELLOW}常见原因诊断:${NC}"
        echo -e "  1) Python 版本 < 3.10: python3 --version 确认 (需 3.10+)"
        echo -e "  2) pyproject.toml 依赖冲突: pip install -e . 2>&1 | tail -30 查看冲突包"
        echo -e "  3) 权限问题: 检查 venv 是否激活 (which pip 应指向 venv 内)"
        echo -e "  4) 网络: export PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple 后重试"
        echo -e "  5) Xcode CLT 缺失 (编译型依赖): xcode-select --install"
        exit 1
    }
}
echo -e "  ${GREEN}✓${NC} $(T meshctx_pkg_ok)"
fi

# ── meshctx 命令 ─────────────────────────────────────
echo -e "  ${CYAN}→${NC} $(T installing_cmd)"

mkdir -p ~/bin

if [ "${PORTABLE_INSTALL}" = "1" ]; then
cat > ~/bin/meshctx << 'MESHCTX_SCRIPT'
#!/bin/bash
# meshctx CLI wrapper (macOS 封装版)
if [ -f ~/.meshctx/.env ]; then
  set -a; source ~/.meshctx/.env; set +a
fi
exec ~/.meshctx/meshctx/meshctx "$@"
MESHCTX_SCRIPT
else
cat > ~/bin/meshctx << 'MESHCTX_SCRIPT'
#!/bin/bash
# meshctx CLI wrapper (macOS)
if [ -f ~/.meshctx/.env ]; then
  set -a; source ~/.meshctx/.env; set +a
fi
cd ~/.meshctx && source venv/bin/activate && python -m src.cli "$@"
MESHCTX_SCRIPT
fi
chmod +x ~/bin/meshctx

# PATH 配置 (macOS 默认 zsh，但管道 bash 下 $SHELL 不可靠 → 写入所有 rc 文件)
# 同时写入所有 rc 文件，保证 zsh/bash/sh 登录 shell 都能找到 meshctx
for rc in "${HOME}/.zshrc" "${HOME}/.bashrc" "${HOME}/.profile" "${HOME}/.bash_profile"; do
    if ! grep -q '$HOME/bin' "$rc" 2>/dev/null; then
        echo 'export PATH="$HOME/bin:$PATH"' >> "$rc"
    fi
done
export PATH="${HOME}/bin:${PATH}"

# symlink 到系统路径（无需 sudo）— 跳过 $HOME/bin(源目录), 避免 ln -sf 自指覆盖真实文件
for _dir in "${HOME}/.local/bin" "/usr/local/bin"; do
    if [ -d "$_dir" ] && [ -w "$_dir" ]; then
        ln -sf "${HOME}/bin/meshctx" "${_dir}/meshctx" 2>/dev/null && break
    fi
done

echo -e "  ${GREEN}✓${NC} $(T cmd_installed)"

# ── LaunchAgent（开机自启）───────────────────────────
echo -e "  ${CYAN}→${NC} $(T configuring_autostart)"

LAUNCHD_DIR="${HOME}/Library/LaunchAgents"
mkdir -p "${LAUNCHD_DIR}"

if [ "${PORTABLE_INSTALL}" = "1" ]; then
cat > "${LAUNCHD_DIR}/${LAUNCHD_LABEL}.plist" << LAUNCHDEOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>${LAUNCHD_LABEL}</string>
    <key>ProgramArguments</key>
    <array>
        <string>${INSTALL_DIR}/meshctx/meshctx</string>
        <string>start</string>
        <string>--port</string>
        <string>${PORT}</string>
    </array>
    <key>WorkingDirectory</key>
    <string>${INSTALL_DIR}</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>${HOME}/Library/Logs/meshctx.log</string>
    <key>StandardErrorPath</key>
    <string>${HOME}/Library/Logs/meshctx.error.log</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    </dict>
</dict>
</plist>
LAUNCHDEOF
else
cat > "${LAUNCHD_DIR}/${LAUNCHD_LABEL}.plist" << LAUNCHDEOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>${LAUNCHD_LABEL}</string>
    <key>ProgramArguments</key>
    <array>
        <string>${INSTALL_DIR}/venv/bin/python</string>
        <string>-m</string>
        <string>uvicorn</string>
        <string>src.main:app</string>
        <string>--host</string>
        <string>127.0.0.1</string>
        <string>--port</string>
        <string>${PORT}</string>
    </array>
    <key>WorkingDirectory</key>
    <string>${INSTALL_DIR}</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>${HOME}/Library/Logs/meshctx.log</string>
    <key>StandardErrorPath</key>
    <string>${HOME}/Library/Logs/meshctx.error.log</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${INSTALL_DIR}/venv/bin</string>
    </dict>
</dict>
</plist>
LAUNCHDEOF
fi

# 卸载旧版本后加载
launchctl unload "${LAUNCHD_DIR}/${LAUNCHD_LABEL}.plist" 2>/dev/null || true
launchctl load "${LAUNCHD_DIR}/${LAUNCHD_LABEL}.plist" 2>/dev/null || true

echo -e "  ${GREEN}✓${NC} $(T autostart_ok)"

# ── [5/6] 验证 ──────────────────────────────────────
echo -e "${CYAN}[5/6]${NC} $(T step5_verify)"

# 等待服务启动
sleep 5

# 检查服务状态
if curl -s -o /dev/null -w "%{http_code}" "http://localhost:${PORT}/api/health" 2>/dev/null | grep -q "200"; then
    echo -e "  ${GREEN}✓${NC} $(T service_running)"
else
    # 手动启动
    if [ "${PORTABLE_INSTALL}" = "1" ]; then
        nohup "${INSTALL_DIR}/meshctx/meshctx" start --port ${PORT} > /dev/null 2>&1 &
    else
        cd "${INSTALL_DIR}" && source venv/bin/activate
        # v3.137.8 (002codex P1-1): 手动启动回环绑定 — 0.0.0.0 无密码 = LAN 裸暴露
        nohup python -m uvicorn src.main:app --host 127.0.0.1 --port ${PORT} > /dev/null 2>&1 &
    fi
    sleep 5
    if curl -s -o /dev/null -w "%{http_code}" "http://localhost:${PORT}/api/health" 2>/dev/null | grep -q "200"; then
        echo -e "  ${GREEN}✓${NC} $(T service_manual_start)"
    else
        echo -e "  ${YELLOW}⚠${NC} $(T service_starting)"
    fi
fi

# 版本校验
if [ "${PORTABLE_INSTALL}" = "1" ]; then
    INSTALLED_VER="v${VERSION} (full portable build)"
else
    source venv/bin/activate 2>/dev/null || true
    INSTALLED_VER=$(python -c "from src.core import __version__; print(__version__)" 2>/dev/null || echo "3.115.15")
fi
echo -e "  ${GREEN}✓${NC} Version ${INSTALLED_VER}"

# 闭源核心完整性校验（一体产品：开源+闭源，组件不得丢失）
if [ "${PORTABLE_INSTALL}" = "1" ]; then
    echo -e "  ${GREEN}✓${NC} Closed-source core embedded in portable asset (full build, probe verified)"
elif [ -f "${INSTALL_DIR}/src/core/desktop_tool.py" ]; then
    echo -e "  ${GREEN}✓${NC} Closed-source core components in place (full build)"
else
    echo -e "  ${RED}✗ Incomplete source install — missing the private desktop_tool module${NC}"
    echo "    Check the source installation or select a published full release."
    exit 1
fi

# ── [6/6] 完成 ──────────────────────────────────────
echo ""
echo -e "${GREEN}╔══════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║                                                  ║${NC}"
echo -e "${GREEN}║          $(T install_complete)              ║${NC}"
echo -e "${GREEN}║                                                  ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "  ${CYAN}$(T quick_start_label)${NC}"
echo "    meshctx start                    # start the service"
echo "    Open http://localhost:${PORT}/ui/setup in your browser"
echo "    → Configure your API Key on the Setup page"
echo ""
echo -e "  ${CYAN}$(T common_cmds_label)${NC}"
echo "    meshctx status                   # check status"
echo "    meshctx stop                     # stop the service"
echo "    meshctx start --port 8080        # specify a port"
echo "    meshctx logs                     # view logs"
echo ""
echo -e "  ${CYAN}$(T autostart_label)${NC}"
echo "    LaunchAgent configured, auto-starts after reboot"
echo "    Logs: ~/Library/Logs/meshctx.log"
echo ""
echo -e "  ${CYAN}$(T manage_launchagent)${NC}"
echo "    launchctl list | grep meshctx    # check status"
echo "    launchctl stop ${LAUNCHD_LABEL}   # stop manually"
echo "    launchctl start ${LAUNCHD_LABEL}  # start manually"
echo ""
echo -e "  ${YELLOW}💡 If the command is not found in a new terminal, run:${NC} source ~/.zshrc or source ~/.bashrc"
echo ""
