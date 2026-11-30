// Disposable native QPalette check; built only by tools/check-qt.py.
#include <QApplication>
#include <QFile>
#include <QJsonDocument>
#include <QJsonObject>
#include <QPalette>
#include <QSettings>
#include <QStyle>
#include <QTextStream>

int main(int argc, char **argv)
{
    QApplication app(argc, argv);
    const QPalette p = app.palette();
    QJsonObject result;
    result["style"] = app.style()->objectName();
    result["window"] = p.color(QPalette::Active, QPalette::Window).name();
    result["text"] = p.color(QPalette::Active, QPalette::WindowText).name();
    result["base"] = p.color(QPalette::Active, QPalette::Base).name();
    result["selection"] = p.color(QPalette::Active, QPalette::Highlight).name();
    result["selected_text"] = p.color(QPalette::Active, QPalette::HighlightedText).name();
    result["disabled_text"] = p.color(QPalette::Disabled, QPalette::WindowText).name();
    result["qt"] = QT_VERSION_STR;
    QTextStream(stdout) << QJsonDocument(result).toJson(QJsonDocument::Compact) << '\n';
    return 0;
}
