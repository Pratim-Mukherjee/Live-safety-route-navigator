from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parent / "03_train_safety_model.py"

_spec = spec_from_file_location("scripts._03_train_safety_model", str(SCRIPT_PATH))
_module = module_from_spec(_spec)
_spec.loader.exec_module(_module)

assign_grid_cell = _module.assign_grid_cell
build_features = _module.build_features
main = _module.main
