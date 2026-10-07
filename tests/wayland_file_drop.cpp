// Native external file-drop receiver. Refuse any live runtime.
#include <QApplication>
#include <QWidget>
#include <QMimeData>
#include <QUrl>
#include <QDragEnterEvent>
#include <QDropEvent>
#include <QFile>
#include <QPainter>
class Receiver : public QWidget {
public:
 QString output;
 Receiver(QString p):output(p){resize(260,130);setWindowTitle("File-Drop-QA");setAcceptDrops(true);}
 void paintEvent(QPaintEvent*) override {QPainter p(this);p.fillRect(rect(),QColor("#163438"));p.setPen(Qt::white);p.drawText(rect(),Qt::AlignCenter,"Drop staged files here");}
 void dragEnterEvent(QDragEnterEvent*e) override {if(e->mimeData()->hasUrls()){e->setDropAction(Qt::CopyAction);e->accept();}}
 void dropEvent(QDropEvent*e) override {QFile file(output);if(!file.open(QIODevice::WriteOnly))return;for(const auto&url:e->mimeData()->urls()){file.write(url.toEncoded());file.write("\n");}file.close();e->setDropAction(Qt::CopyAction);e->accept();}
};
int main(int argc,char**argv){if(argc!=2 || !qEnvironmentVariable("XDG_RUNTIME_DIR").startsWith("/tmp/mqa-"))return 2;QApplication a(argc,argv);a.setDesktopFileName("martin-file-drop-qa");Receiver s(argv[1]);s.show();return a.exec();}
