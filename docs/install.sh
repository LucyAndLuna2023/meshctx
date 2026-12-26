#!/bin/bash
# ═══════════════════════════════════════════════════════
# meshctx One-Click Install v8
# Usage: curl -fsSL https://raw.githubusercontent.com/LucyAndLuna2023/meshctx/main/install.sh | bash
# i18n: MESHCTX_LANG=zh|en|ja|ko|fr|de|es|it|ar (default: auto from LANG env)
# ═══════════════════════════════════════════════════════
set -e

GREEN='\033[0;32m'; CYAN='\033[0;36m'; YELLOW='\033[0;33m'; RED='\033[0;31m'; NC='\033[0m'
BOLD='\033[1m'

# ── i18n ─────────────────────────────────────────────
detect_lang() {
    if [ -n "$MESHCTX_LANG" ]; then echo "$MESHCTX_LANG"; return; fi
    # 默认统一英文显示；如需其他语言显式设置 MESHCTX_LANG=zh|ja|...
    echo "en"
}
LANG_CHOICE=$(detect_lang)
T() {
    case "$1" in
    header_installer)
        case "$LANG_CHOICE" in
            zh) echo "meshctx v${VERSION} 一键安装" ;;
            en) echo "meshctx v${VERSION} One-Click Install" ;;
            ja) echo "meshctx v${VERSION} ワンクリックインストール" ;;
            ko) echo "meshctx v${VERSION} 원클릭 설치" ;;
            fr) echo "meshctx v${VERSION} Installation en un clic" ;;
            de) echo "meshctx v${VERSION} Ein-Klick-Installation" ;;
            es) echo "meshctx v${VERSION} Instalación en un clic" ;;
            it) echo "meshctx v${VERSION} Installazione con un clic" ;;
            ar) echo "meshctx v${VERSION} تثبيت بنقرة واحدة" ;;
            ru) echo "meshctx v${VERSION} установка в один клик" ;;
        esac
        ;;
    step_stop)
        case "$LANG_CHOICE" in
            zh) echo '停止旧版本...' ;;
            en) echo 'Stopping old version...' ;;
            ja) echo '古いバージョンを停止中...' ;;
            ko) echo '이전 버전 중지 중...' ;;
            fr) echo 'Arrêt de l'\''ancienne version...' ;;
            de) echo 'Alte Version wird beendet...' ;;
            es) echo 'Deteniendo versión anterior...' ;;
            it) echo 'Arresto della versione precedente...' ;;
            ar) echo 'إيقاف الإصدار القديم...' ;;
            ru) echo 'Остановка старой версии...' ;;
        esac
        ;;
    stopped_ok)
        case "$LANG_CHOICE" in
            zh) echo "已停止旧服务并释放端口 ${PORT}" ;;
            en) echo "Stopped old service, freed port ${PORT}" ;;
            ja) echo "古いサービスを停止し、ポート ${PORT} を解放しました" ;;
            ko) echo "이전 서비스 중지 및 포트 ${PORT} 해제됨" ;;
            fr) echo "Ancien service arrêté, port ${PORT} libéré" ;;
            de) echo "Alter Dienst beendet, Port ${PORT} freigegeben" ;;
            es) echo "Servicio anterior detenido, puerto ${PORT} liberado" ;;
            it) echo "Vecchio servizio arrestato, porta ${PORT} liberata" ;;
            ar) echo "تم إيقاف الخدمة القديمة وتحرير المنفذ ${PORT}" ;;
            ru) echo "Старая служба остановлена, порт ${PORT} освобождён" ;;
        esac
        ;;
    no_stop_needed)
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
        esac
        ;;
    step_check)
        case "$LANG_CHOICE" in
            zh) echo '检查环境...' ;;
            en) echo 'Checking environment...' ;;
            ja) echo '環境を確認中...' ;;
            ko) echo '환경 확인 중...' ;;
            fr) echo 'Vérification de l'\''environnement...' ;;
            de) echo 'Umgebung wird geprüft...' ;;
            es) echo 'Comprobando entorno...' ;;
            it) echo 'Verifica dell'\''ambiente in corso...' ;;
            ar) echo 'التحقق من البيئة...' ;;
            ru) echo 'Проверка окружения...' ;;
        esac
        ;;
    need_python)
        case "$LANG_CHOICE" in
            zh) echo '需要 Python 3.10+，请先安装: apt install python3' ;;
            en) echo 'Requires Python 3.10+, install: apt install python3' ;;
            ja) echo 'Python 3.10+ が必要です。インストール: apt install python3' ;;
            ko) echo 'Python 3.10+ 필요, 설치: apt install python3' ;;
            fr) echo 'Python 3.10+ requis, installez: apt install python3' ;;
            de) echo 'Python 3.10+ erforderlich, installieren: apt install python3' ;;
            es) echo 'Requiere Python 3.10+, instale: apt install python3' ;;
            it) echo 'Richiede Python 3.10+, installa: apt install python3' ;;
            ar) echo 'يتطلب Python 3.10+، ثبّت: apt install python3' ;;
            ru) echo 'Требуется Python 3.10+, установите: apt install python3' ;;
        esac
        ;;
    need_python_ver)
        case "$LANG_CHOICE" in
            zh) echo "需要 Python 3.10+，当前 ${PY_VER}" ;;
            en) echo "Requires Python 3.10+, current ${PY_VER}" ;;
            ja) echo "Python 3.10+ が必要です。現在 ${PY_VER}" ;;
            ko) echo "Python 3.10+ 필요, 현재 ${PY_VER}" ;;
            fr) echo "Python 3.10+ requis, actuel ${PY_VER}" ;;
            de) echo "Python 3.10+ erforderlich, aktuell ${PY_VER}" ;;
            es) echo "Requiere Python 3.10+, actual ${PY_VER}" ;;
            it) echo "Richiede Python 3.10+, attuale ${PY_VER}" ;;
            ar) echo "يتطلب Python 3.10+، الإصدار الحالي ${PY_VER}" ;;
            ru) echo "Требуется Python 3.10+, текущая версия ${PY_VER}" ;;
        esac
        ;;
    step_download)
        case "$LANG_CHOICE" in
            zh) echo "下载 meshctx v${VERSION}..." ;;
            en) echo "Downloading meshctx v${VERSION}..." ;;
            ja) echo "meshctx v${VERSION} をダウンロード中..." ;;
            ko) echo "meshctx v${VERSION} 다운로드 중..." ;;
            fr) echo "Téléchargement de meshctx v${VERSION}..." ;;
            de) echo "meshctx v${VERSION} wird heruntergeladen..." ;;
            es) echo "Descargando meshctx v${VERSION}..." ;;
            it) echo "Scaricamento di meshctx v${VERSION} in corso..." ;;
            ar) echo "جاري تنزيل meshctx v${VERSION}..." ;;
            ru) echo "Скачивание meshctx v${VERSION}..." ;;
        esac
        ;;
    download_ok)
        case "$LANG_CHOICE" in
            zh) echo '下载完成' ;;
            en) echo 'Download complete' ;;
            ja) echo 'ダウンロード完了' ;;
            ko) echo '다운로드 완료' ;;
            fr) echo 'Téléchargement terminé' ;;
            de) echo 'Download abgeschlossen' ;;
            es) echo 'Descarga completa' ;;
            it) echo 'Download completato' ;;
            ar) echo 'اكتمل التنزيل' ;;
            ru) echo 'Скачивание завершено' ;;
        esac
        ;;
    download_fail)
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
        esac
        ;;
    download_fail_hint)
        case "$LANG_CHOICE" in
            zh) echo '请检查网络连接，或手动下载:' ;;
            en) echo 'Check network, or download manually:' ;;
            ja) echo 'ネットワークを確認するか、手動でダウンロードしてください:' ;;
            ko) echo '네트워크를 확인하거나 수동으로 다운로드하세요:' ;;
            fr) echo 'Vérifiez le réseau ou téléchargez manuellement:' ;;
            de) echo 'Netzwerk prüfen oder manuell herunterladen:' ;;
            es) echo 'Verifique la red o descargue manualmente:' ;;
            it) echo 'Controlla la rete o scarica manualmente:' ;;
            ar) echo 'تحقق من الشبكة أو نزّل يدوياً:' ;;
            ru) echo 'Проверьте сеть или скачайте вручную:' ;;
        esac
        ;;
    step_install)
        case "$LANG_CHOICE" in
            zh) echo '安装中...' ;;
            en) echo 'Installing...' ;;
            ja) echo 'インストール中...' ;;
            ko) echo '설치 중...' ;;
            fr) echo 'Installation en cours...' ;;
            de) echo 'Installation läuft...' ;;
            es) echo 'Instalando...' ;;
            it) echo 'Installazione in corso...' ;;
            ar) echo 'جاري التثبيت...' ;;
            ru) echo 'Установка...' ;;
        esac
        ;;
    backup_config)
        case "$LANG_CHOICE" in
            zh) echo '已备份用户配置' ;;
            en) echo 'User config backed up' ;;
            ja) echo 'ユーザー設定をバックアップしました' ;;
            ko) echo '사용자 설정 백업 완료' ;;
            fr) echo 'Configuration utilisateur sauvegardée' ;;
            de) echo 'Benutzerkonfiguration gesichert' ;;
            es) echo 'Configuración de usuario respaldada' ;;
            it) echo 'Configurazione utente salvata' ;;
            ar) echo 'تم نسخ إعدادات المستخدم احتياطياً' ;;
            ru) echo 'Настройки пользователя сохранены' ;;
        esac
        ;;
    extract_fail)
        case "$LANG_CHOICE" in
            zh) echo '解压失败' ;;
            en) echo 'Extraction failed' ;;
            ja) echo '展開失敗' ;;
            ko) echo '압축 해제 실패' ;;
            fr) echo 'Échec de l'\''extraction' ;;
            de) echo 'Entpacken fehlgeschlagen' ;;
            es) echo 'Error de extracción' ;;
            it) echo 'Estrazione fallita' ;;
            ar) echo 'فشل فك الضغط' ;;
            ru) echo 'Ошибка распаковки' ;;
        esac
        ;;
    config_restored)
        case "$LANG_CHOICE" in
            zh) echo '配置已恢复' ;;
            en) echo 'Config restored' ;;
            ja) echo '設定を復元しました' ;;
            ko) echo '설정 복원됨' ;;
            fr) echo 'Configuration restaurée' ;;
            de) echo 'Konfiguration wiederhergestellt' ;;
            es) echo 'Configuración restaurada' ;;
            it) echo 'Configurazione ripristinata' ;;
            ar) echo 'تمت استعادة الإعدادات' ;;
            ru) echo 'Настройки восстановлены' ;;
        esac
        ;;
    no_python_found)
        case "$LANG_CHOICE" in
            zh) echo '未找到 Python >= 3.8，请先安装 Python' ;;
            en) echo 'Python >= 3.8 not found, install Python first' ;;
            ja) echo 'Python 3.8 以上が見つかりません。先にPythonをインストールしてください' ;;
            ko) echo 'Python 3.8 이상을 찾을 수 없습니다. Python을 먼저 설치하세요' ;;
            fr) echo 'Python >= 3.8 introuvable, installez Python d'\''abord' ;;
            de) echo 'Python >= 3.8 nicht gefunden, zuerst Python installieren' ;;
            es) echo 'Python >= 3.8 no encontrado, instale Python primero' ;;
            it) echo 'Python >= 3.8 non trovato, installa prima Python' ;;
            ar) echo 'لم يتم العثور على Python >= 3.8، ثبّت Python أولاً' ;;
            ru) echo 'Python >= 3.8 не найден, установите Python' ;;
        esac
        ;;
    using_python)
        case "$LANG_CHOICE" in
            zh) echo '使用 Python' ;;
            en) echo 'Using Python' ;;
            ja) echo 'Python を使用' ;;
            ko) echo 'Python 사용' ;;
            fr) echo 'Utilisation de Python' ;;
            de) echo 'Python wird verwendet' ;;
            es) echo 'Usando Python' ;;
            it) echo 'Utilizzo di Python' ;;
            ar) echo 'استخدام Python' ;;
            ru) echo 'Использование Python' ;;
        esac
        ;;
    venv_fail)
        case "$LANG_CHOICE" in
            zh) echo '创建虚拟环境失败' ;;
            en) echo 'Failed to create venv' ;;
            ja) echo '仮想環境の作成に失敗しました' ;;
            ko) echo '가상 환경 생성 실패' ;;
            fr) echo 'Échec de la création de l'\''environnement virtuel' ;;
            de) echo 'Venv-Erstellung fehlgeschlagen' ;;
            es) echo 'Error al crear el entorno virtual' ;;
            it) echo 'Creazione dell'\''ambiente virtuale fallita' ;;
            ar) echo 'فشل إنشاء البيئة الافتراضية' ;;
            ru) echo 'Ошибка создания виртуального окружения' ;;
        esac
        ;;
    dep_fail)
        case "$LANG_CHOICE" in
            zh) echo '依赖安装失败' ;;
            en) echo 'Dependency install failed' ;;
            ja) echo '依存関係のインストールに失敗しました' ;;
            ko) echo '의존성 설치 실패' ;;
            fr) echo 'Échec de l'\''installation des dépendances' ;;
            de) echo 'Abhängigkeitsinstallation fehlgeschlagen' ;;
            es) echo 'Error al instalar dependencias' ;;
            it) echo 'Installazione delle dipendenze fallita' ;;
            ar) echo 'فشل تثبيت التبعيات' ;;
            ru) echo 'Ошибка установки зависимостей' ;;
        esac
        ;;
    install_done)
        case "$LANG_CHOICE" in
            zh) echo '安装完成' ;;
            en) echo 'Installation complete' ;;
            ja) echo 'インストール完了' ;;
            ko) echo '설치 완료' ;;
            fr) echo 'Installation terminée' ;;
            de) echo 'Installation abgeschlossen' ;;
            es) echo 'Instalación completa' ;;
            it) echo 'Installazione completata' ;;
            ar) echo 'اكتمل التثبيت' ;;
            ru) echo 'Установка завершена' ;;
        esac
        ;;
    step_verify)
        case "$LANG_CHOICE" in
            zh) echo '验证安装...' ;;
            en) echo 'Verifying installation...' ;;
            ja) echo 'インストールを検証中...' ;;
            ko) echo '설치 확인 중...' ;;
            fr) echo 'Vérification de l'\''installation...' ;;
            de) echo 'Installation wird überprüft...' ;;
            es) echo 'Verificando instalación...' ;;
            it) echo 'Verifica dell'\''installazione in corso...' ;;
            ar) echo 'التحقق من التثبيت...' ;;
            ru) echo 'Проверка установки...' ;;
        esac
        ;;
    version_ok)
        case "$LANG_CHOICE" in
            zh) echo "版本 ${INSTALLED_VER} 验证通过" ;;
            en) echo "Version ${INSTALLED_VER} verified" ;;
            ja) echo "バージョン ${INSTALLED_VER} 検証済み" ;;
            ko) echo "버전 ${INSTALLED_VER} 확인됨" ;;
            fr) echo "Version ${INSTALLED_VER} vérifiée" ;;
            de) echo "Version ${INSTALLED_VER} verifiziert" ;;
            es) echo "Versión ${INSTALLED_VER} verificada" ;;
            it) echo "Versione ${INSTALLED_VER} verificata" ;;
            ar) echo "تم التحقق من الإصدار ${INSTALLED_VER}" ;;
            ru) echo "Версия ${INSTALLED_VER} подтверждена" ;;
        esac
        ;;
    version_warn)
        case "$LANG_CHOICE" in
            zh) echo "版本 ${INSTALLED_VER}（期望 ${VERSION}）" ;;
            en) echo "Version ${INSTALLED_VER} (expected ${VERSION})" ;;
            ja) echo "バージョン ${INSTALLED_VER}（期待値 ${VERSION}）" ;;
            ko) echo "버전 ${INSTALLED_VER} (예상 ${VERSION})" ;;
            fr) echo "Version ${INSTALLED_VER} (attendu ${VERSION})" ;;
            de) echo "Version ${INSTALLED_VER} (erwartet ${VERSION})" ;;
            es) echo "Versión ${INSTALLED_VER} (esperada ${VERSION})" ;;
            it) echo "Versione ${INSTALLED_VER} (attesa ${VERSION})" ;;
            ar) echo "الإصدار ${INSTALLED_VER} (المتوقع ${VERSION})" ;;
            ru) echo "Версия ${INSTALLED_VER} (ожидается ${VERSION})" ;;
        esac
        ;;
    install_banner)
        case "$LANG_CHOICE" in
            zh) echo 'meshctx 安装完成！ 🎉' ;;
            en) echo 'meshctx Installed! 🎉' ;;
            ja) echo 'meshctx インストール完了！ 🎉' ;;
            ko) echo 'meshctx 설치 완료! 🎉' ;;
            fr) echo 'meshctx installé ! 🎉' ;;
            de) echo 'meshctx installiert! 🎉' ;;
            es) echo '¡meshctx instalado! 🎉' ;;
            it) echo 'meshctx installato! 🎉' ;;
            ar) echo 'تم تثبيت meshctx! 🎉' ;;
            ru) echo 'meshctx установлен! 🎉' ;;
        esac
        ;;
    quick_start)
        case "$LANG_CHOICE" in
            zh) echo '快速开始' ;;
            en) echo 'Quick Start' ;;
            ja) echo 'クイックスタート' ;;
            ko) echo '빠른 시작' ;;
            fr) echo 'Démarrage rapide' ;;
            de) echo 'Schnellstart' ;;
            es) echo 'Inicio rápido' ;;
            it) echo 'Avvio rapido' ;;
            ar) echo 'بداية سريعة' ;;
            ru) echo 'Быстрый старт' ;;
        esac
        ;;
    cmd_start)
        case "$LANG_CHOICE" in
            zh) echo '启动服务' ;;
            en) echo 'Start service' ;;
            ja) echo 'サービス起動' ;;
            ko) echo '서비스 시작' ;;
            fr) echo 'Démarrer le service' ;;
            de) echo 'Dienst starten' ;;
            es) echo 'Iniciar servicio' ;;
            it) echo 'Avvia servizio' ;;
            ar) echo 'بدء الخدمة' ;;
            ru) echo 'Запуск службы' ;;
        esac
        ;;
    open_browser)
        case "$LANG_CHOICE" in
            zh) echo "浏览器打开 http://localhost:${PORT}/ui/setup" ;;
            en) echo "Open http://localhost:${PORT}/ui/setup" ;;
            ja) echo "ブラウザで http://localhost:${PORT}/ui/setup を開く" ;;
            ko) echo "브라우저에서 http://localhost:${PORT}/ui/setup 열기" ;;
            fr) echo "Ouvrir http://localhost:${PORT}/ui/setup" ;;
            de) echo "http://localhost:${PORT}/ui/setup öffnen" ;;
            es) echo "Abrir http://localhost:${PORT}/ui/setup" ;;
            it) echo "Apri http://localhost:${PORT}/ui/setup" ;;
            ar) echo "افتح http://localhost:${PORT}/ui/setup" ;;
            ru) echo "Откройте http://localhost:${PORT}/ui/setup" ;;
        esac
        ;;
    setup_api)
        case "$LANG_CHOICE" in
            zh) echo '在 Setup 页面配置 API Key' ;;
            en) echo 'Configure API Key on Setup page' ;;
            ja) echo 'Setup ページで API キーを設定' ;;
            ko) echo 'Setup 페이지에서 API 키 구성' ;;
            fr) echo 'Configurez la clé API sur la page Setup' ;;
            de) echo 'API-Key auf der Setup-Seite konfigurieren' ;;
            es) echo 'Configure la clave API en la página Setup' ;;
            it) echo 'Configura la chiave API nella pagina Setup' ;;
            ar) echo 'اضبط مفتاح API في صفحة الإعداد' ;;
            ru) echo 'Настройте API-ключ на странице настроек' ;;
        esac
        ;;
    open_dashboard)
        case "$LANG_CHOICE" in
            zh) echo '打开 Dashboard 查看状态' ;;
            en) echo 'Open Dashboard to view status' ;;
            ja) echo 'Dashboard を開いて状態を確認' ;;
            ko) echo 'Dashboard 열어 상태 확인' ;;
            fr) echo 'Ouvrez le tableau de bord pour voir l'\''état' ;;
            de) echo 'Dashboard öffnen um Status anzuzeigen' ;;
            es) echo 'Abra el panel para ver el estado' ;;
            it) echo 'Apri la Dashboard per vedere lo stato' ;;
            ar) echo 'افتح لوحة التحكم لعرض الحالة' ;;
            ru) echo 'Откройте панель управления для просмотра статуса' ;;
        esac
        ;;
    tip_refresh)
        case "$LANG_CHOICE" in
            zh) echo '首次访问：按 Ctrl+Shift+R 强制刷新浏览器缓存' ;;
            en) echo 'First visit: press Ctrl+Shift+R to force-refresh browser cache' ;;
            ja) echo '初回アクセス: Ctrl+Shift+R でブラウザキャッシュを強制リフレッシュ' ;;
            ko) echo '첫 방문: Ctrl+Shift+R로 브라우저 캐시 강제 새로고침' ;;
            fr) echo 'Première visite : Ctrl+Shift+R pour vider le cache du navigateur' ;;
            de) echo 'Erster Besuch: Strg+Shift+R zum Leeren des Browser-Caches' ;;
            es) echo 'Primera visita: Ctrl+Shift+R para forzar actualización de caché' ;;
            it) echo 'Prima visita: premi Ctrl+Shift+R per forzare l'\''aggiornamento della cache' ;;
            ar) echo 'أول زيارة: اضغط Ctrl+Shift+R لتحديث ذاكرة التخزين المؤقت' ;;
            ru) echo 'При первом визите: Ctrl+Shift+R для обновления кэша' ;;
        esac
        ;;
    common_cmds)
        case "$LANG_CHOICE" in
            zh) echo '常用命令' ;;
            en) echo 'Common Commands' ;;
            ja) echo 'よく使うコマンド' ;;
            ko) echo '자주 쓰는 명령어' ;;
            fr) echo 'Commandes courantes' ;;
            de) echo 'Häufige Befehle' ;;
            es) echo 'Comandos comunes' ;;
            it) echo 'Comandi comuni' ;;
            ar) echo 'أوامر شائعة' ;;
            ru) echo 'Частые команды' ;;
        esac
        ;;
    tip_abnormal)
        case "$LANG_CHOICE" in
            zh) echo '如果页面显示异常，请按 Ctrl+Shift+R 强制刷新浏览器缓存' ;;
            en) echo 'If page looks broken, press Ctrl+Shift+R to force-refresh browser cache' ;;
            ja) echo 'ページが崩れている場合は Ctrl+Shift+R でブラウザキャッシュを強制リフレッシュ' ;;
            ko) echo '페이지가 깨져 보이면 Ctrl+Shift+R로 브라우저 캐시 강제 새로고침' ;;
            fr) echo 'Si la page semble cassée, faites Ctrl+Shift+R pour vider le cache' ;;
            de) echo 'Falls die Seite defekt aussieht: Strg+Shift+R zum Leeren des Browser-Caches' ;;
            es) echo 'Si la página se ve mal, presione Ctrl+Shift+R para forzar actualización' ;;
            it) echo 'Se la pagina appare rotta, premi Ctrl+Shift+R per forzare l'\''aggiornamento della cache' ;;
            ar) echo 'إذا بدت الصفحة معطلة، اضغط Ctrl+Shift+R لتحديث ذاكرة التخزين المؤقت' ;;
            ru) echo 'Если страница не работает, нажмите Ctrl+Shift+R' ;;
        esac
        ;;
    run_now)
        case "$LANG_CHOICE" in
            zh) echo '立即运行' ;;
            en) echo 'Run now' ;;
            ja) echo '今すぐ実行' ;;
            ko) echo '지금 실행' ;;
            fr) echo 'Exécuter maintenant' ;;
            de) echo 'Jetzt ausführen' ;;
            es) echo 'Ejecutar ahora' ;;
            it) echo 'Esegui ora' ;;
            ar) echo 'شغّل الآن' ;;
            ru) echo 'Запустить сейчас' ;;
        esac
        ;;
    cmd_path_ok)
        case "$LANG_CHOICE" in
            zh) echo 'meshctx 命令已添加到 PATH（无需 sudo）' ;;
            en) echo 'meshctx command added to PATH (no sudo)' ;;
            ja) echo 'meshctx コマンドを PATH に追加しました（sudo不要）' ;;
            ko) echo 'meshctx 명령이 PATH에 추가됨 (sudo 불필요)' ;;
            fr) echo 'Commande meshctx ajoutée au PATH (sans sudo)' ;;
            de) echo 'meshctx-Befehl zum PATH hinzugefügt (kein sudo)' ;;
            es) echo 'Comando meshctx añadido al PATH (sin sudo)' ;;
            it) echo 'Comando meshctx aggiunto al PATH (senza sudo)' ;;
            ar) echo 'تمت إضافة أمر meshctx إلى PATH (بدون sudo)' ;;
            ru) echo 'Команда meshctx добавлена в PATH (без sudo)' ;;
        esac
        ;;
    new_terminal)
        case "$LANG_CHOICE" in
            zh) echo '新终端执行: source $SHELL_RC    # 或重新打开终端' ;;
            en) echo 'New terminal: source $SHELL_RC    # or reopen terminal' ;;
            ja) echo '新しい端末: source $SHELL_RC    # または端末を再起動' ;;
            ko) echo '새 터미널: source $SHELL_RC    # 또는 터미널 재시작' ;;
            fr) echo 'Nouveau terminal : source $SHELL_RC    # ou rouvrez le terminal' ;;
            de) echo 'Neues Terminal: source $SHELL_RC    # oder Terminal neu öffnen' ;;
            es) echo 'Nuevo terminal: source $SHELL_RC    # o reabra el terminal' ;;
            it) echo 'Nuovo terminale: source $SHELL_RC    # o riapri il terminale' ;;
            ar) echo 'طرفية جديدة: source $SHELL_RC    # أو أعد فتح الطرفية' ;;
            ru) echo 'Новый терминал: source $SHELL_RC    # или переоткройте терминал' ;;
        esac
        ;;
    auto_stopped)
        case "$LANG_CHOICE" in
            zh) echo '旧进程已自动停止，无冲突' ;;
            en) echo 'Old process auto-stopped, no conflicts' ;;
            ja) echo '古いプロセスを自動停止しました。競合なし' ;;
            ko) echo '이전 프로세스 자동 중지, 충돌 없음' ;;
            fr) echo 'Ancien processus arrêté automatiquement, aucun conflit' ;;
            de) echo 'Alter Prozess automatisch beendet, keine Konflikte' ;;
            es) echo 'Proceso antiguo detenido automáticamente, sin conflictos' ;;
            it) echo 'Vecchio processo arrestato automaticamente, nessun conflitto' ;;
            ar) echo 'تم إيقاف العملية القديمة تلقائياً، لا يوجد تعارض' ;;
            ru) echo 'Старый процесс остановлен автоматически, конфликтов нет' ;;
        esac
        ;;
    *) echo "$1" ;;
    esac
}

INSTALL_DIR="${HOME}/.meshctx"
VERSION="3.137.28"
REPO="LucyAndLuna2023/meshctx"

# v3.137.8 (codex 需求锁定): 端口解析 = MESHCTX_PORT env > ~/.meshctx/.env 持久化 > 默认 3001
# 默认不漂移; 持久化仅由显式 opt-in 写入
# v3.137.8 (002codex B3): 无效持久化端口必须受控报错 (此前静默回退 3001 照样
# PREFLIGHT_OK, 与 CLI 行为分裂); 只有"该行不存在"才回默认 3001
_persist_err() {
    echo -e "  ${RED}🔴 ~/.meshctx/.env 中的 MESHCTX_PORT='$_persisted' 无效 (需 1-65535 纯数字)。${NC}"
    echo -e "  ${YELLOW}处置: 修正或删除该行后重跑安装。${NC}"
}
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
        # v3.137.8 (002codex B3): "该行存在但值为空/非数字" 同属非法配置 → 受控报错;
        # 只有"该行不存在"才回默认 3001
        case "$_persisted" in
            ''|*[!0-9]*) _persist_err; exit 1 ;;
            *) PORT="$_persisted" ;;
        esac
    fi
fi

echo ""
echo -e "  ${CYAN}  ╔══════════════════════════════════════════╗${NC}"
echo -e "  ${CYAN}  ║     $(T header_installer)              ║${NC}"
echo -e "  ${CYAN}  ╚══════════════════════════════════════════╝${NC}"
echo ""

# ── 停止旧版本 ──────────────────────────────────────
# Choose a verified package before touching an existing service or user data.
fail_install() { printf 'MeshCtx: %s\n' "$*" >&2; exit 1; }
PORTABLE_MODE=1
WORK=""
CLI="$INSTALL_DIR/meshctx-linux"
SWAPPING=0
HAD_CLI=0
LAUNCHER_SWAP=0
HAD_LAUNCHER=0
cleanup_install() {
    local rc=$? restore=0
    trap - EXIT INT TERM HUP
    set +e
    if [ "$rc" -ne 0 ]; then
        if [ "$LAUNCHER_SWAP" = 1 ]; then
            if [ -e "$WORK/old-launcher" ] || [ -L "$WORK/old-launcher" ]; then
                mv -Tf -- "$WORK/old-launcher" "$HOME/bin/meshctx" || restore=1
            elif [ "$HAD_LAUNCHER" = 0 ]; then
                rm -f -- "$HOME/bin/meshctx"
            fi
        fi
        if [ "$SWAPPING" = 1 ]; then
            if [ -e "$WORK/previous" ] || [ -L "$WORK/previous" ]; then
                if [ -e "$CLI" ] || [ -L "$CLI" ]; then
                    mv -T -- "$CLI" "$WORK/failed" || restore=1
                fi
                mv -T -- "$WORK/previous" "$CLI" || restore=1
            elif [ "$HAD_CLI" = 0 ] && [ -e "$CLI" ]; then
                mv -T -- "$CLI" "$WORK/failed" || restore=1
            fi
        fi
    fi
    if [ "$restore" = 0 ]; then
        rm -rf -- "$WORK"
    else
        echo "Could not restore all files. Recovery directory: $WORK" >&2
    fi
    exit "$rc"
}

probe_cli() {
    local dir="$1" home output resource
    [ -d "$dir" ] && [ ! -L "$dir" ] && [ -f "$dir/meshctx" ] &&
        [ -x "$dir/meshctx" ] && [ ! -L "$dir/meshctx" ] ||
        fail_install "Missing Linux CLI executable."
    for resource in auth.js auth.css getting-started.html legal-i18n.js profile.html; do
        [ -s "$dir/_internal/docs/$resource" ] || fail_install "Incomplete web resources: $resource."
    done
    home=$(mktemp -d "$WORK/probe.XXXXXXXX")
    if ! output=$(cd "$home" &&
        unset MESHCTX_HOME MESHCTX_CONFIG MESHCTX_DIR MESHCTX_PROFILE MESHCTX_DATA_DIR MESHCTX_QUIET &&
        HOME="$home" PYTHONWARNINGS=default "$dir/meshctx" model add deepseek:chat --key sk-gate-verify 2>&1); then
        fail_install "Linux CLI startup probe failed."
    fi
    if grep -qi 'STUB mode' <<<"$output" || ! grep -q 'enc:' "$home/.meshctx/config.yaml" 2>/dev/null; then
        fail_install "Linux CLI failed the embedded core check."
    fi
}

prepare_linux_package() {
    local url expected archive mirror have=0
    archive="$WORK/meshctx-linux.tar.gz"
    url="${MESHCTX_PORTABLE_URL:-https://github.com/$REPO/releases/download/v$VERSION/meshctx-linux.tar.gz}"
    expected="${MESHCTX_PORTABLE_SHA256:-}"
    if [ -n "${MESHCTX_PORTABLE_FILE:-}" ]; then
        [ -z "${MESHCTX_PORTABLE_URL:-}" ] || fail_install "Choose one package source."
        [ -n "$expected" ] || fail_install "Set MESHCTX_PORTABLE_SHA256 for a local archive."
        cp -- "$MESHCTX_PORTABLE_FILE" "$archive" || fail_install "Cannot read local archive."
    else
        if [ -z "$expected" ]; then
            case "$url" in https://*) ;; *) fail_install "A trusted SHA-256 is required for local packages." ;; esac
            _dl "$url.sha256" "$WORK/checksum" || fail_install "No public Linux checksum for v$VERSION. Check GitHub Releases. Existing installation unchanged."
            expected=$(awk 'NR==1 {print $1}' "$WORK/checksum")
        fi
        [[ "$expected" =~ ^[0-9A-Fa-f]{64}$ ]] || fail_install "Invalid Linux SHA-256."
        if _dl "$url" "$archive"; then
            have=1
        elif [ -z "${MESHCTX_PORTABLE_URL:-}" ]; then
            # Mirrors supply only the binary, never the trusted checksum.
            for mirror in https://ghfast.top/ https://gh-proxy.com/ https://ghproxy.net/; do
                if _dl "$mirror$url" "$archive"; then have=1; break; fi
            done
        fi
        [ "$have" = 1 ] || fail_install "Full Linux download failed. Existing installation unchanged."
    fi
    [[ "$expected" =~ ^[0-9A-Fa-f]{64}$ ]] || fail_install "Invalid Linux SHA-256."
    printf '%s  meshctx-linux.tar.gz\n' "$expected" | (cd "$WORK" && sha256sum -c -) ||
        fail_install "Checksum mismatch. Existing installation unchanged."
    mkdir "$WORK/unpack"
    tar -xzf "$archive" -C "$WORK/unpack" --no-same-owner --no-same-permissions meshctx-linux ||
        fail_install "Cannot extract Linux package."
    probe_cli "$WORK/unpack/meshctx-linux"
}
_dl() {
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL --proto '=https,file' --proto-redir '=https' --connect-timeout 20 --max-time 900 --retry 2 -o "$2" "$1"
    else
        wget -q --https-only --timeout=120 --tries=2 -O "$2" "$1"
    fi
}
if [ "${MESHCTX_PREFLIGHT_ONLY:-0}" != 1 ]; then
    case "$#:${1:-}" in 0:|1:--exact) ;; *) fail_install "Unsupported installer options." ;; esac
    WORK=$(mktemp -d "$HOME/.meshctx-install.XXXXXXXX")
    trap cleanup_install EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    trap 'exit 129' HUP
    if [ -n "${MESHCTX_SRC_TARBALL:-}" ]; then
        [ "$#" = 0 ] && [ -z "${MESHCTX_PORTABLE_URL:-}${MESHCTX_PORTABLE_FILE:-}${MESHCTX_PORTABLE_SHA256:-}" ] ||
            fail_install "Choose either explicit source or a packaged release."
        PORTABLE_MODE=0
        TARBALL="$WORK/meshctx-src.tar.gz"
        cp -- "$MESHCTX_SRC_TARBALL" "$TARBALL"
        tar tzf "$TARBALL" >/dev/null || fail_install "Invalid source archive."
        echo "Explicit source install selected. The public source alone does not include the private core."
    else
        echo "Verifying full Linux package v$VERSION before installation."
        prepare_linux_package
    fi
fi

echo -e "${CYAN}[1/5]${NC} $(T step_stop)"
KILLED=0
# 停止本机 uvicorn
# v3.137.8: 归属判据见 _owned_check (cwd 在 ${INSTALL_DIR} 之下的前缀匹配)
# 停止 meshctx 产品 CLI 进程 — v3.137.8 (002codex B1 实杀实证): pkill 模式杀掉了
# foreign 的 python3 -m src.cli (live probe BEFORE_ALIVE=0 AFTER_ALIVE=1)。
# v3.137.8 (002codex B1 终版): 归属判据 = 进程 cwd 在本安装目录 ${INSTALL_DIR} 之下
# (路径前缀匹配, 非 "meshctx" 子串) — foreign 同名/同参数进程 (任意 cwd) 一律不杀。
# 实证: foreign python3 -m src.cli (cwd=/tmp/.../meshctx-foreign-owned-probe) 曾被子串
# 归属误杀 (002codex live probe); portable 宽 pkill "meshctx-linux/meshctx" 同罪。
_owned_check() {
    # $1=PID → 返回 0 表示归属本安装 (cwd 在 INSTALL_DIR 之下)
    local _cwd=""
    [ -L "/proc/$1/cwd" ] && _cwd=$(readlink "/proc/$1/cwd" 2>/dev/null) || return 1
    case "$_cwd" in
        "${INSTALL_DIR}"|"${INSTALL_DIR}/"*) return 0 ;;
    esac
    # 兼容 portable 封装版进程: cmdline 可执行路径必须锚定**本安装** (${INSTALL_DIR} 前缀)
    # v3.137.8 (002codex B1): 全局同布局兜底 */.meshctx/meshctx-linux/meshctx* 废除 —
    # foreign 装在自己 HOME 下的同布局 exe (cwd 在外) 曾被误杀 (live proven)
    local _cmd=""
    [ -r "/proc/$1/cmdline" ] && _cmd=$(tr '\0' ' ' < "/proc/$1/cmdline" 2>/dev/null)
    case "$_cmd" in
        "${INSTALL_DIR}/meshctx-linux/meshctx"*|"${INSTALL_DIR}/"*) return 0 ;;
    esac
    return 1
}
for _pid in $(pgrep -f "uvicorn.*src.main" 2>/dev/null); do
    if _owned_check "$_pid"; then
        kill -9 "$_pid" 2>/dev/null || true
        KILLED=1
    fi
done
for _pid in $(pgrep -f "python3? -m src\.cli" 2>/dev/null); do
    if _owned_check "$_pid"; then
        kill -9 "$_pid" 2>/dev/null || true
        KILLED=1
    fi
done
# 停止 PyInstaller 封装版进程 — v3.137.8: 宽 pkill 废除, 同样逐 PID 归属校验
for _pid in $(pgrep -f "meshctx-linux/meshctx" 2>/dev/null); do
    if _owned_check "$_pid"; then
        kill -9 "$_pid" 2>/dev/null || true
        KILLED=1
    fi
done
sleep 1

# ── v3.137.8 端口预检 (002codex 修复单 meshctx-port-conflict-fix-20261024-codex-001) ──
# 旧逻辑依赖 ss -tlnp 提取 PID — 普通用户对 docker/他人进程看不到 PID → 整个检查分支
# 被跳过 → 无警告照常提示 3001, 打开却是别人的服务 (fail-open, .21/.137 两代实测)。
# 新逻辑: TCP 连接探测占用 + /health 身份识别, 完全不依赖 PID/权限。
port_occupied() {
    if command -v ss >/dev/null 2>&1 && ss -tln 2>/dev/null | grep -q ":${1} "; then
        return 0
    fi
    if command -v lsof >/dev/null 2>&1 && lsof -ti:"$1" >/dev/null 2>&1; then
        return 0
    fi
    (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null && { exec 3>&- 3<&-; return 0; }
    return 1
}
is_meshctx_port() {
    # v3.137.8 (002codex P1): 必须含稳定身份字段 service=="meshctx" 且含 version —
    # 仅查 version 可被 foreign 服务 {"version":"9.9.9"} 伪造 (实机复现)
    command -v curl >/dev/null 2>&1 || return 1
    local h
    h=$(curl -sf -m 3 "http://127.0.0.1:${1}/health" 2>/dev/null) || return 1
    echo "$h" | grep -q '"version"' || return 1
    echo "$h" | grep -q '"service": *"meshctx"'
}
# 替代端口校验: 范围 1-65535 + 未被占用 + 真实 bind 通过 (三关全过才可用)
validate_replacement_port() {
    local p="$1"
    case "$p" in
        ''|*[!0-9]*) echo "无效端口号 (非数字)"; return 1 ;;
    esac
    if [ "$p" -lt 1 ] || [ "$p" -gt 65535 ]; then
        echo "端口超出范围 (1-65535)"; return 1
    fi
    if port_occupied "$p"; then
        echo "端口 ${p} 也被占用"; return 1
    fi
    if ! python3 -c "import socket; s=socket.socket(); s.bind(('127.0.0.1', ${p})); s.close()" 2>/dev/null; then
        echo "端口 ${p} 真实 bind 失败 (权限/保留范围)"; return 1
    fi
    return 0
}
persist_port() {
    local envf="${HOME}/.meshctx/.env"
    mkdir -p "$(dirname "$envf")" 2>/dev/null
    touch "$envf" 2>/dev/null || return 1
    sed -i '/^MESHCTX_PORT=/d' "$envf" 2>/dev/null
    echo "MESHCTX_PORT=${1}" >> "$envf"
    return 0
}
# 非交互判定: curl|bash 时脚本的 stdin 是管道 (非 TTY)
INTERACTIVE=0
if [ -t 0 ] && [ -t 1 ]; then INTERACTIVE=1; fi

# v3.137.8 (002codex P1): 显式/持久化端口同样过范围校验 —
# 此前 MESHCTX_PORT=99999 (env 或 .env) 直过预检, 装完 CLI bind OverflowError
_port_err=$(python3 - "$PORT" <<'PYEOF'
import socket, sys
p = int(sys.argv[1])
if p < 1 or p > 65535:
    print(f"端口 {p} 超出范围 1-65535"); sys.exit(1)
PYEOF
)
if [ -n "$_port_err" ]; then
    if [ "$INTERACTIVE" = "1" ]; then
        echo -e "  ${RED}🔴 MESHCTX_PORT=${PORT} 不可用: ${_port_err}${NC}"
        printf "  输入替代端口 (1-65535, 需空闲且可 bind), 或 Ctrl+C 中止: "
        while true; do
            read -r _newport
            _e2=$(python3 - "$_newport" <<'PYEOF2'
import socket, sys
p = int(sys.argv[1])
if p < 1 or p > 65535:
    print(f"端口 {p} 超出范围 1-65535"); sys.exit(1)
PYEOF2
)
            if [ -z "$_e2" ]; then PORT="$_newport"; persist_port "$PORT"; break; fi
            echo -e "  ${YELLOW}✗ ${_e2} — 请重输${NC}"
        done
    else
        echo -e "  ${RED}🔴 MESHCTX_PORT=${PORT} 不可用: ${_port_err}${NC}"
        echo -e "  ${RED}✗ 非交互环境无法确认处置 — 安装中止 (exit 1)。${NC}"
        echo -e "  ${YELLOW}处置: 用有效的 MESHCTX_PORT (1-65535 且空闲) 重跑安装。${NC}"
        exit 1
    fi
fi

# 预检执行 (在停止旧版本之后 — 老的 meshctx 进程已被上面的 pgrep 清理)
if port_occupied "$PORT"; then
    if is_meshctx_port "$PORT"; then
        echo -e "  ${GREEN}ℹ${NC} 端口 ${PORT} 上已是 MeshCtx 服务在运行 — 本次安装将更新文件, 服务保持运行。"
        MESHCTX_ALREADY_RUNNING=1
    else
        echo -e "  ${RED}🔴 端口 ${PORT} 已被其它服务占用 (非 MeshCtx)。${NC}"
        if [ "$INTERACTIVE" = "1" ]; then
            echo -e "  占用者信息 (尽力识别):"
            ss -tlnp 2>/dev/null | grep ":${PORT} " | sed 's/^/    /' || true
            docker ps --filter "publish=${PORT}" --format '    容器: {{.Names}} ({{.Image}}) {{.Ports}}' 2>/dev/null || true
            printf "  选择: [1] 中止安装  [2] 指定其它端口继续 (输入端口号): "
            read -r _choice
            if [ "$_choice" = "2" ]; then
                _valid=0
                while [ "$_valid" = "0" ]; do
                    printf "  新端口号 (1-65535, 需空闲且可 bind): "
                    read -r _newport
                    if _err=$(validate_replacement_port "$_newport"); then
                        _valid=1
                    else
                        echo -e "  ${YELLOW}✗ ${_err} — 请重输或 Ctrl+C 中止${NC}"
                    fi
                done
                PORT="$_newport"
                persist_port "$PORT" && echo -e "  ${GREEN}✓${NC} 已持久化 MESHCTX_PORT=${PORT} 到 ~/.meshctx/.env"
            else
                echo -e "${RED}✗ 已按你的选择中止。请先释放端口 ${PORT} 或用 MESHCTX_PORT=<端口> 重跑安装。${NC}"
                exit 1
            fi
        else
            # 非交互 (curl | bash / CI): fail-fast — 禁止安装后提示一个打不开的 URL
            echo -e "  ${RED}✗ 非交互环境下端口冲突无法确认处置 — 安装中止 (exit 1)。${NC}"
            echo -e "  ${YELLOW}处置方式 (任选):${NC}"
            echo -e "    a) 停止占用 ${PORT} 的服务后重跑安装"
            echo -e "    b) 显式指定端口: MESHCTX_PORT=<端口> curl -fsSL ... | bash"
            echo -e "  排查: ss -tlnp | grep :${PORT}   (或: docker ps --filter publish=${PORT})"
            exit 1
        fi
    fi
fi

if [ "$KILLED" = "1" ]; then
    echo -e "  ${GREEN}✓${NC} $(T stopped_ok)"
else
    echo -e "  ${GREEN}✓${NC} $(T no_stop_needed)"
fi

# v3.137.8: 端口空闲但可能不可 bind (如 <1024 特权端口) — 真实 bind 校验
if ! port_occupied "$PORT"; then
    _bind_err=$(python3 - "$PORT" <<'PYEOF3'
import socket, sys
try:
    s = socket.socket(); s.bind(("127.0.0.1", int(sys.argv[1]))); s.close()
except OSError as e:
    print(f"端口 {sys.argv[1]} 真实 bind 失败: {e}"); sys.exit(1)
PYEOF3
)
    if [ -n "$_bind_err" ]; then
        if [ "$INTERACTIVE" = "1" ]; then
            echo -e "  ${RED}🔴 ${_bind_err}${NC}"
            printf "  输入替代端口 (1-65535, 需空闲且可 bind), 或 Ctrl+C 中止: "
            while true; do
                read -r _newport
                _e3=$(python3 - "$_newport" <<'PYEOF4'
import socket, sys
p = int(sys.argv[1])
if p < 1 or p > 65535:
    print(f"端口 {p} 超出范围 1-65535"); sys.exit(1)
try:
    s = socket.socket(); s.bind(("127.0.0.1", p)); s.close()
except OSError as e:
    print(f"端口 {p} 真实 bind 失败: {e}"); sys.exit(1)
PYEOF4
)
                if [ -z "$_e3" ]; then PORT="$_newport"; persist_port "$PORT"; break; fi
                echo -e "  ${YELLOW}✗ ${_e3} — 请重输${NC}"
            done
        else
            echo -e "  ${RED}🔴 ${_bind_err}${NC}"
            echo -e "  ${RED}✗ 非交互环境无法确认处置 — 安装中止 (exit 1)。${NC}"
            echo -e "  ${YELLOW}处置: MESHCTX_PORT=<1-65535 且空闲可 bind 的端口> 重跑安装。${NC}"
            exit 1
        fi
    fi
fi

# v3.137.8 测试钩子: 仅执行端口预检后退出 (供行为级守门测试, 不执行安装)
if [ "${MESHCTX_PREFLIGHT_ONLY:-0}" = "1" ]; then
    echo "PREFLIGHT_OK PORT=${PORT}"
    exit 0
fi

# ── Check Python ──────────────────────────────────────
echo -e "${CYAN}[2/5]${NC} $(T step_check)"
python3 --version >/dev/null 2>&1 || {
    echo -e "${RED}✗ $(T need_python)"
    exit 1
}
PY_VER=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
PY_OK=$(python3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" 2>/dev/null && echo 1 || echo 0)
if [ "$PY_OK" = "0" ]; then
    echo -e "${RED}✗ $(T need_python_ver)"
    exit 1
fi
echo -e "  ${GREEN}✓${NC} Python ${PY_VER}"

echo -e "${CYAN}[3/5]${NC} Installing verified files"
CONFIG_BACKUP=""
if [ "$PORTABLE_MODE" != 1 ] && [ -d "${INSTALL_DIR}" ]; then
    # 备份用户的重要配置文件（Key、模型配置等）
    CONFIG_BACKUP=$(mktemp -d "$WORK/config.XXXXXXXX")
    for f in config.yaml .env provider_config.json; do
        if [ -f "${INSTALL_DIR}/${f}" ]; then
            cp "${INSTALL_DIR}/${f}" "${CONFIG_BACKUP}/${f}" 2>/dev/null || true
        fi
    done
    # 备份 CLI 历史输入记录（.history_*）与非 default profile 数据（profiles/）与激活 profile 标记
    for h in "${INSTALL_DIR}"/.history_*; do
        [ -e "$h" ] && cp -a "$h" "${CONFIG_BACKUP}/" 2>/dev/null || true
    done
    if [ -d "${INSTALL_DIR}/profiles" ]; then
        cp -a "${INSTALL_DIR}/profiles" "${CONFIG_BACKUP}/" 2>/dev/null || true
    fi
    [ -f "${INSTALL_DIR}/.active_profile" ] && cp "${INSTALL_DIR}/.active_profile" "${CONFIG_BACKUP}/" 2>/dev/null || true
    # 2026-08-25 004meshctx 审计修复 (P1): 重装不得丢失用户数据 — 备份全部数据目录
    # data/ 含 projects/agents/conversations 持久化; 其余为记忆/会话/知识库等运行数据
    for d in data conversations agents knowledge memories goals genomes heartbeats backups diff_backups crew_templates archives; do
        if [ -d "${INSTALL_DIR}/${d}" ]; then
            cp -a "${INSTALL_DIR}/${d}" "${CONFIG_BACKUP}/" 2>/dev/null || true
        fi
    done
    # 也备份项目根目录的 provider_config.json（如果在别处）
    [ -z "$CONFIG_BACKUP" ] || echo -e "  ${GREEN}✓${NC} $(T backup_config)"
fi

# v3.137.8 (用户事故: 升级后配置/key 丢失 — INSTALL_DIR=数据目录同体, rm -rf 全灭):
# 就地覆盖升级 — tar 解压时排除全部数据/配置 (白名单保护), 用户数据原地保留
# 双保险: 前置 CONFIG_BACKUP 备份仍保留 (升级失败可回滚)
mkdir -p "${INSTALL_DIR}"

if [ "$PORTABLE_MODE" = "1" ]; then
    if [ -e "$CLI" ] || [ -L "$CLI" ]; then HAD_CLI=1; fi
    SWAPPING=1
    if [ "$HAD_CLI" = 1 ]; then mv -T -- "$CLI" "$WORK/previous"; fi
    mv -T -- "$WORK/unpack/meshctx-linux" "$CLI"
    probe_cli "$CLI"
    echo "Portable build includes closed-source core (full build)"
else
    _SOURCE_STAGE=$(mktemp -d "$WORK/meshctx-source.XXXXXXXX") || exit 1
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

# ── Restore user config ────────────────────────────────────
if [ -n "$CONFIG_BACKUP" ] && [ -d "$CONFIG_BACKUP" ]; then
    RESTORED=0
    for f in config.yaml .env; do
        if [ -f "${CONFIG_BACKUP}/${f}" ]; then
            cp "${CONFIG_BACKUP}/${f}" "${INSTALL_DIR}/${f}" 2>/dev/null || true
            RESTORED=1
        fi
    done
    # provider_config.json 位于项目根目录
    if [ -f "${CONFIG_BACKUP}/provider_config.json" ]; then
        cp "${CONFIG_BACKUP}/provider_config.json" "${INSTALL_DIR}/provider_config.json" 2>/dev/null || true
        RESTORED=1
    fi
    # CLI 历史 / profiles / 激活标记 一并恢复（与备份对应，重装不得丢失组件）
    for h in "${CONFIG_BACKUP}"/.history_*; do
        [ -e "$h" ] && cp -a "$h" "${INSTALL_DIR}/" 2>/dev/null || true
    done
    if [ -d "${CONFIG_BACKUP}/profiles" ]; then
        cp -a "${CONFIG_BACKUP}/profiles" "${INSTALL_DIR}/" 2>/dev/null || true
    fi
    [ -f "${CONFIG_BACKUP}/.active_profile" ] && cp "${CONFIG_BACKUP}/.active_profile" "${INSTALL_DIR}/" 2>/dev/null || true
    # 2026-08-25 004meshctx 审计修复 (P1): 恢复全部用户数据目录 (与备份对应)
    for d in data conversations agents knowledge memories goals genomes heartbeats backups diff_backups crew_templates archives; do
        if [ -d "${CONFIG_BACKUP}/${d}" ]; then
            cp -a "${CONFIG_BACKUP}/${d}" "${INSTALL_DIR}/" 2>/dev/null || true
            RESTORED=1
        fi
    done
    rm -rf "$CONFIG_BACKUP"
    [ "$RESTORED" = "0" ] || echo -e "  ${GREEN}✓${NC} $(T config_restored)"
fi

cd "${INSTALL_DIR}"

if [ "$PORTABLE_MODE" = "1" ]; then
    echo -e "  ${GREEN}✓${NC} $(T install_done) (PyInstaller portable build, no Python dependency install needed)"
else
# venv — robust creation with multiple fallbacks
PYTHON_BIN=""
for p in python3 python3.11 python3.12 python3.10 python; do
    if command -v "$p" >/dev/null 2>&1; then
        ver=$($p --version 2>&1 | grep -oP '\d+\.\d+' | head -1)
        major=$(echo "$ver" | cut -d. -f1)
        minor=$(echo "$ver" | cut -d. -f2)
        if [ "$major" -ge 3 ] && [ "$minor" -ge 8 ] 2>/dev/null; then
            PYTHON_BIN="$p"
            break
        fi
    fi
done

if [ -z "$PYTHON_BIN" ]; then
    echo -e "${RED}✗ $(T no_python_found)${NC}"
    echo -e "  Ubuntu/Debian: sudo apt install python3 python3-venv python3-pip"
    echo -e "  CentOS/RHEL:   sudo yum install python3 python3-pip"
    echo -e "  macOS:         brew install python@3.12"
    exit 1
fi

echo -e "  ${CYAN}→${NC} $(T using_python): $PYTHON_BIN ($($PYTHON_BIN --version))"

if [ ! -d "venv" ]; then
    # Try standard venv first
    $PYTHON_BIN -m venv venv 2>/dev/null || {
        # Fallback: ensurepip + venv
        $PYTHON_BIN -m ensurepip --upgrade 2>/dev/null || true
        $PYTHON_BIN -m venv venv --without-pip 2>/dev/null && {
            source venv/bin/activate
            curl -sS https://bootstrap.pypa.io/get-pip.py | $PYTHON_BIN 2>/dev/null || true
        } || {
            # Last resort: virtualenv
            pip install virtualenv 2>/dev/null || $PYTHON_BIN -m pip install virtualenv 2>/dev/null
            $PYTHON_BIN -m virtualenv venv 2>/dev/null || {
                echo -e "${RED}✗ $(T venv_fail)${NC}"
                echo -e "  Ubuntu/Debian: sudo apt install python3-venv python3-pip"
                echo -e "  CentOS/RHEL:   sudo yum install python3-pip && pip3 install virtualenv"
                echo -e "  Arch:          sudo pacman -S python-virtualenv"
                exit 1
            }
        }
    }
fi
source venv/bin/activate

# 依赖
pip install -q --upgrade pip 2>/dev/null
pip install -q -r requirements.txt 2>/dev/null || {
    pip install -q fastapi uvicorn pydantic numpy openai jinja2 httpx pyyaml aiofiles packaging python-multipart playwright 2>/dev/null || {
        echo -e "${YELLOW}→ Dependency install failed, retrying with error details:${NC}"
        pip install fastapi uvicorn pydantic numpy openai jinja2 httpx pyyaml aiofiles packaging python-multipart playwright || {
            echo -e "${RED}✗ $(T dep_fail)${NC}"
            echo -e "${YELLOW}  Hint: 网络/证书问题 → export PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple 后重试${NC}"
            exit 1
        }
    }
}

# Playwright 浏览器内核 (meshctx browser 子命令需要, 001geo审计建议 2026-08-16)
pip install -q playwright 2>/dev/null || true
$PYTHON_BIN -m playwright install chromium --with-deps 2>/dev/null || $PYTHON_BIN -m playwright install chromium 2>/dev/null || true

fi

# meshctx 命令
mkdir -p ~/bin
if [ "$PORTABLE_MODE" = "1" ]; then
cat > "$WORK/launcher" << 'SCRIPT'
#!/bin/bash
if [ -f ~/.meshctx/.env ]; then
  set -a; source ~/.meshctx/.env; set +a
fi
exec ~/.meshctx/meshctx-linux/meshctx "$@"
SCRIPT
else
cat > "$WORK/launcher" << 'SCRIPT'
#!/bin/bash
if [ -f ~/.meshctx/.env ]; then
  set -a; source ~/.meshctx/.env; set +a
fi
cd ~/.meshctx && source venv/bin/activate && python -m src.cli "$@"
SCRIPT
fi
chmod 755 "$WORK/launcher"
if [ -e "$HOME/bin/meshctx" ] || [ -L "$HOME/bin/meshctx" ]; then
    [ ! -d "$HOME/bin/meshctx" ] || fail_install "CLI launcher path is a directory."
    HAD_LAUNCHER=1
    cp -a -- "$HOME/bin/meshctx" "$WORK/old-launcher"
fi
LAUNCHER_SWAP=1
mv -Tf -- "$WORK/launcher" "$HOME/bin/meshctx"

# PATH — 支持 bash/zsh/fish
SHELL_RC=""
for rc in "$HOME/.zshrc" "$HOME/.bashrc" "$HOME/.profile" "$HOME/.bash_profile"; do
    if [ -f "$rc" ] || [ "$SHELL" = "/bin/zsh" -a "$rc" = "$HOME/.zshrc" ]; then
        SHELL_RC="$rc"
        break
    fi
done
[ -z "$SHELL_RC" ] && SHELL_RC="$HOME/.bashrc"

if ! grep -qF '$HOME/bin' "$SHELL_RC" 2>/dev/null; then
    echo "export PATH=\"\$HOME/bin:\$PATH\"" >> "$SHELL_RC"
fi
export PATH="$HOME/bin:$PATH"

# Some distributions already link ~/bin to ~/.local/bin.
SYMLINK_OK=0
mkdir -p "$HOME/.local/bin"
if [ "$HOME/bin" -ef "$HOME/.local/bin" ] ||
    ln -sfnT "$HOME/bin/meshctx" "$HOME/.local/bin/meshctx" 2>/dev/null; then
    SYMLINK_OK=1
fi

echo -e "  ${GREEN}✓${NC} $(T install_done)"

# ── Verify ────────────────────────────────────────────
echo -e "${CYAN}[5/6]${NC} $(T step_verify)"
if [ "$PORTABLE_MODE" = "1" ]; then
    if [ -x "${INSTALL_DIR}/meshctx-linux/meshctx" ]; then
        echo -e "  ${GREEN}✓${NC} $(T version_ok) (full portable build, closed-source core embedded)"
    else
        echo -e "  ${YELLOW}⚠${NC} $(T version_warn)"
    fi
else
    source venv/bin/activate
    INSTALLED_VER=$(python -c "from src.core import __version__; print(__version__)" 2>/dev/null || echo "?")
    if [ "$INSTALLED_VER" = "$VERSION" ]; then
        echo -e "  ${GREEN}✓${NC} $(T version_ok)"
    else
        echo -e "  ${YELLOW}⚠${NC} $(T version_warn)"
    fi
fi

# ── 闭源核心组件 (meshctx-core · 一体产品) ─────────────────
# 开源 + 闭源是一个整体产品：提供 MESHCTX_CORE_TOKEN 则一并安装闭源核心
# （从私有仓库 LucyAndLuna2023/meshctx-core 拉取真实核心算法模块），
# 未提供 token 则保留开源 stub 降级，之后可随时重跑补装。
if [ "$PORTABLE_MODE" = "1" ]; then
    echo -e "  ${CYAN}[6/6]${NC} Full portable build already includes closed-source core, no extra install needed"
else
CORE_TOKEN="${MESHCTX_CORE_TOKEN:-}"
if [ -z "$CORE_TOKEN" ] && [ -f "${INSTALL_DIR}/.env" ]; then
    CORE_TOKEN=$(sed -n 's/^MESHCTX_CORE_TOKEN=//p' "${INSTALL_DIR}/.env" 2>/dev/null | tr -d '"'"'"'\r')
fi
if [ -n "$CORE_TOKEN" ] && command -v git >/dev/null 2>&1; then
    echo -e "${CYAN}[6/6]${NC} Installing closed-source core meshctx-core ..."
    CORE_TMP=$(mktemp -d)
    CORE_CLONE_OK=0
    git clone --depth 1 "https://${CORE_TOKEN}@github.com/LucyAndLuna2023/meshctx-core.git" "${CORE_TMP}/core" >/dev/null 2>&1 && CORE_CLONE_OK=1
    if [ "$CORE_CLONE_OK" != "1" ] && [ -n "${MESHCTX_GIT_PROXY:-}" ]; then
        git -c http.proxy="$MESHCTX_GIT_PROXY" -c https.proxy="$MESHCTX_GIT_PROXY" clone --depth 1 "https://${CORE_TOKEN}@github.com/LucyAndLuna2023/meshctx-core.git" "${CORE_TMP}/core" >/dev/null 2>&1 && CORE_CLONE_OK=1
    fi
    if [ "$CORE_CLONE_OK" = "1" ]; then
        # 真实核心算法模块递归落地到 src/core（跳过顶层 __init__.py 保留开源 stub 路由,
        # 闭源业务模块覆盖同名 stub + 补入闭源独有模块, 检测逻辑按 desktop_tool.py 落地判定完整版）
        # 与 install-mac.sh 保持一致：递归复制 + 保留子目录结构，未来核心新增子目录模块也不遗漏
        (cd "${CORE_TMP}/core/src/core" && find . -name '*.py' ! -path './__init__.py' | tar -cf - -T -) | (cd "${INSTALL_DIR}/src/core" && tar -xf -)
        echo -e "  ${GREEN}✓${NC} Closed-source core installed as one product (full build)"
    else
        echo -e "${YELLOW}⚠ Closed-source core fetch failed (token/network) — continuing with open-source build (full engine, Open Core). Re-run with MESHCTX_CORE_TOKEN to add the core later${NC}"
    fi
    rm -rf "${CORE_TMP}"
fi
if [ -z "$CORE_TOKEN" ] || ! command -v git >/dev/null 2>&1; then
    echo -e "${CYAN}[6/6]${NC} No MESHCTX_CORE_TOKEN — installing open-source build (full engine, Open Core)."
    echo "    Closed-source core (meshctx-core) is an optional enhancement layer; set MESHCTX_CORE_TOKEN and re-run to add it later."
fi
fi

# ── Done ────────────────────────────────────────────
echo ""
echo -e "${GREEN}╔══════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║                                                  ║${NC}"
echo -e "${GREEN}║          $(T install_banner)                     ║${NC}"
echo -e "${GREEN}║                                                  ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════════════╝${NC}"
echo ""
echo "Existing login and port settings have been preserved."

if [ "$KILLED" = "1" ]; then
    echo -e "  ${GREEN}✓${NC} $(T auto_stopped)"
fi
echo -e "  ${CYAN}$(T quick_start):${NC}"
echo "    meshctx start                    # $(T cmd_start)"
echo "    $(T open_browser)"
echo "    → $(T setup_api)"
echo "    → $(T open_dashboard)"
echo ""
echo -e "  ${YELLOW}💡${NC} $(T tip_refresh)"
echo ""
echo -e "  ${CYAN}$(T common_cmds):${NC}"
echo "    meshctx status                   # view status"
echo "    meshctx stop                     # stop service"
echo "    meshctx start --port 8080        # specify port"
echo ""
echo -e "  ${YELLOW}💡${NC} $(T tip_abnormal)"
echo ""
echo -e "  ${GREEN}👉 $(T run_now):${NC}  meshctx start    # $(T cmd_start)"
[ "$SYMLINK_OK" = "1" ] && echo -e "  ${GREEN}✓${NC} $(T cmd_path_ok)"
echo -e "  ${YELLOW}💡${NC} $(T new_terminal)"
echo ""
