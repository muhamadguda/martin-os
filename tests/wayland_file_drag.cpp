// Native external file drag. Refuse any live runtime.
#include <QApplication>
#include <QWidget>
#include <QDrag>
#include <QMimeData>
#include <QUrl>
#include <QMouseEvent>
#include <QPainter>
class Source : public QWidget {
public:
 QString path;
 Source(QString p):path(p){resize(240,100);setWindowTitle("File-Drag-QA");}
 void paintEvent(QPaintEvent*) override {QPainter p(this);p.fillRect(rect(),QColor("#163438"));p.setPen(Qt::white);p.drawText(rect(),Qt::AlignCenter,"Drag the selected file to Martin");}
 void mouseMoveEvent(QMouseEvent*e) override {if(!(e->buttons() & Qt::LeftButton))return;fprintf(stderr,"DRAG START\n");auto*d=new QDrag(this);auto*m=new QMimeData;m->setUrls({QUrl::fromLocalFile(path)});d->setMimeData(m);fprintf(stderr,"DRAG END %d\n",int(d->exec(Qt::CopyAction)));d->deleteLater();}
};
int main(int argc,char**argv){if(argc!=2 || !qEnvironmentVariable("XDG_RUNTIME_DIR").startsWith("/tmp/mqa-"))return 2;QApplication a(argc,argv);a.setDesktopFileName("martin-file-drag-qa");Source s(argv[1]);s.show();return a.exec();}
