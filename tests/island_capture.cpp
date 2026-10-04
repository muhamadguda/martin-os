// Offscreen-only host for the real Island. JSON lines on stdin drive checks/captures.
// Build/run through island_fake_daemon.py --test; never connects to the live daemon.
#include <QString>
#include <QBitArray>
#include <QGuiApplication>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QQmlExpression>
#include <QQuickWindow>
#include <QSocketNotifier>
#include <QJsonDocument>
#include <QJsonObject>
#include <QTest>
#include <iostream>

int main(int argc, char **argv) {
    qputenv("QT_QPA_PLATFORM", "offscreen");
    QGuiApplication app(argc, argv);
    if (!qEnvironmentVariable("MARTIN_WS").startsWith("ws://127.0.0.1:")
        || qEnvironmentVariable("MARTIN_WS").contains(":47800")) return 2;
    QQmlApplicationEngine engine;
    engine.load(QUrl::fromLocalFile(QString::fromLocal8Bit(argv[1])));
    if (engine.rootObjects().isEmpty()) return 3;
    auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().first());
    auto eval = [&](QString code) {
        QQmlExpression expression(QQmlEngine::contextForObject(window), window, code);
        QVariant result = expression.evaluate();
        if (expression.hasError()) qFatal("%s", qPrintable(expression.error().toString()));
        return result;
    };
    QSocketNotifier input(0, QSocketNotifier::Read);
    QObject::connect(&input, &QSocketNotifier::activated, [&] {
        std::string line;
        if (!std::getline(std::cin, line)) { app.quit(); return; }
        auto command = QJsonDocument::fromJson(QByteArray::fromStdString(line)).object();
        bool ok = true;
        QString op = command["op"].toString();
        if (op == "check") ok = eval(command["expr"].toString()).toBool();
        else if (op == "eval") eval(command["expr"].toString());
        else if (op == "click" || op == "hover") {
            auto *hit = window->findChild<QQuickWindow *>("chipHit");
            int i = command["index"].toInt();
            if (!hit || !hit->isVisible()) {
                std::cout << "{\"ok\":false,\"error\":\"Chip input window is hidden\"}" << std::endl;
                return;
            }
            int x = eval(QString("chipRep.itemAt(%1).x + chipRep.itemAt(%1).width / 2").arg(i)).toInt();
            if (op == "click") QTest::mouseClick(hit, Qt::LeftButton, Qt::NoModifier, QPoint(x, 12));
            else QTest::mouseMove(hit, QPoint(x, 12));
        } else if (op == "bay-click" || op == "bay-hover") {
            // A tap on one island of the task bay: index, part = body | cancel | chip (+ chip number).
            auto *hit = window->findChild<QQuickWindow *>("bayHit");
            ok = hit && hit->isVisible();
            if (ok) {
                QVariantMap p = eval(QString("bay.probe(%1, '%2', %3)").arg(command["index"].toInt())
                                     .arg(command["part"].toString("body")).arg(command["chip"].toInt())).toMap();
                QPoint pt(p["x"].toInt(), p["y"].toInt());
                ok = p["ok"].toBool();
                if (ok && op == "bay-click") QTest::mouseClick(hit, Qt::LeftButton, Qt::NoModifier, pt);
                else if (ok) QTest::mouseMove(hit, pt);
            }
        } else if (op == "capture") {
            // grabWindow captures only this offscreen surface, never the desktop.
            QImage frame = window->grabWindow();
            ok = !frame.isNull() && frame.save(command["path"].toString());
        } else if (op == "quit") app.quit();
        else ok = false;
        std::cout << QJsonDocument(QJsonObject{{"ok", ok}, {"op", op},
                     {"expr", command["expr"]},
                     {"ambient", window->property("ambientKind").toString()},
                     {"chipsLive", window->property("chipsLive").toBool()},
                     {"bay", eval("bay.count").toInt()}}).toJson(QJsonDocument::Compact).constData() << std::endl;
    });
    return app.exec();
}
