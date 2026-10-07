#include <QApplication>
#include <QWidget>
#include <QVBoxLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QCheckBox>
#include <QSlider>
#include <QProgressBar>
#include <QListWidget>
#include <QStyle>
#include <QTimer>
#include <iostream>
int main(int argc,char **argv){
 if(!qEnvironmentVariable("XDG_RUNTIME_DIR").startsWith("/tmp/mqa-"))return 2;
 QApplication app(argc,argv);app.setDesktopFileName("martin-appearance-qa");QWidget w;w.setWindowTitle("Martin OS · native Qt widgets");w.resize(640,610);auto *layout=new QVBoxLayout(&w);layout->setContentsMargins(24,24,24,24);layout->setSpacing(16);
 auto *heading=new QLabel("A considered workspace");QFont f=heading->font();f.setPointSize(22);heading->setFont(f);layout->addWidget(heading);layout->addWidget(new QLabel("Native Qt · realm colors, fonts, icons and Kvantum controls"));
 auto *entry=new QLineEdit("A clear place to begin");layout->addWidget(entry);auto *row=new QHBoxLayout;row->addWidget(new QPushButton("Create task"));row->addWidget(new QPushButton("Preview"));auto *disabled=new QPushButton("Waiting");disabled->setEnabled(false);row->addWidget(disabled);layout->addLayout(row);
 auto *check=new QCheckBox("Remember this workspace");check->setChecked(true);layout->addWidget(check);auto *list=new QListWidget;list->addItems({"Agent activity","Mission results","Saved routines"});list->setCurrentRow(1);layout->addWidget(list);auto *slider=new QSlider(Qt::Horizontal);slider->setValue(62);layout->addWidget(slider);auto *progress=new QProgressBar;progress->setValue(68);layout->addWidget(progress);w.show();entry->setFocus();
 QTimer::singleShot(500,[&](){std::cout<<app.style()->objectName().toStdString()<<" "<<app.palette().color(QPalette::Window).name().toStdString()<<" "<<app.palette().color(QPalette::WindowText).name().toStdString()<<" "<<app.font().family().toStdString()<<std::endl;});return app.exec();}
