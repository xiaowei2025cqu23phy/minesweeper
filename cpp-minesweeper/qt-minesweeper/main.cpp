#include <QApplication>
#include <QScreen>
#include "minesweeper_widget.h"

int main(int argc, char** argv)
{
    QApplication app(argc, argv);
    app.setOrganizationName("Scanmines");
    app.setApplicationName("Scanmines");
    console::MinesweeperWidget window;
    const QSize available = window.screen()->availableGeometry().size() - QSize(20, 56);
    window.resize(window.size().boundedTo(available));
    window.show();
    return app.exec();
}
