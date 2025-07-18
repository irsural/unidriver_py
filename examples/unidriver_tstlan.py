import sys
from pathlib import Path

from dotenv import load_dotenv

SRC_FOLDER = Path(__file__).resolve().parent.parent
GUI_FOLDER = SRC_FOLDER / 'examples' / 'gui'
load_dotenv(SRC_FOLDER / 'unidriver_py' / '.env')
sys.path.append(SRC_FOLDER.as_posix())

import traceback
from distutils.sysconfig import get_python_lib

from irspy.qt.ui_to_py import (  # type: ignore[import]
    compile_ts,
    convert_resources,
    convert_ui,
    create_translate,
)
from PyQt5.QtWidgets import QApplication

from unidriver_py.unidriver import (
    UnidriverDeviceBuilder,
    UnidriverDLLWrapper,
    UnidriverIO,
    UnidriverScheme,
)

convert_resources(f'{get_python_lib()}/irspy/qt/resources', f'{GUI_FOLDER}/ui/resources')
convert_ui(f'{GUI_FOLDER}/ui/', f'{GUI_FOLDER}/ui/py', resources_path='examples.gui.ui.resources')
create_translate(f'{GUI_FOLDER}/', f'{GUI_FOLDER}/ui/translations/en.ts', True)
compile_ts(f'{GUI_FOLDER}/ui/translations', f'{GUI_FOLDER}/ui/translations')
from examples.gui.widgets import MainWidget


def excepthook(exc_type, exc_value, exc_tb) -> None:  # type: ignore
    tb = ''.join(traceback.format_exception(exc_type, exc_value, exc_tb))
    print(f'!!! UNHANDLED EXCEPTION !!!\n {tb}')
    QApplication.quit()


def main() -> int:
    sys.excepthook = excepthook
    unidriver_dll = UnidriverDLLWrapper()
    dev_builder = UnidriverDeviceBuilder(unidriver_dll)
    dev_io = UnidriverIO(unidriver_dll)
    scheme = UnidriverScheme(unidriver_dll)

    qapp = QApplication(sys.argv)
    qapp.setStyle('Fusion')
    widget = MainWidget(dev_builder, dev_io, scheme)
    widget.show()
    return qapp.exec()


if __name__ == '__main__':
    main()
