# Victoria 2 Map Editor (v3.1)

> [!WARNING]
> **EXPERIMENTAL VERSION**: This tool is currently in a testing phase. It is **NOT recommended** for serious or production-level mod development at this stage. Use it at your own risk and always keep backups of your mod files.

Professional map editor for Victoria 2 (Clausewitz Engine).

## Key Features

- **Modern Interface**: Clean and professional UI built with PySide6.
- **High Performance**: Optimized map rendering using NumPy and PIL.
- **Advanced Management**:
  - History and province attribute editor.
  - Population (POPs) management system.
  - State and region configuration.
  - Automated province creation wizard.
- **Reliable Backend**: Robust parser for Clausewitz files with backup support.

## Known Limitations & Debugging State

As this is a development version, several features are still being refined:

- **Province Attributes**: Some attributes like `port = yes`, `railroad = X`, or specific historical triggers may contain debug artifacts or loose formatting. The editor is still being tuned to handle all vanilla and mod-specific edge cases.
- **POP Management**: Population data loading is currently limited. POPs may not correctly load or sync according to the selected scenario date in all scenarios. Use this feature with caution.
- **Experimental Logic**: Some background processes (like automated continent detection) are still in an "early access" state and may require manual verification.

## Installation

1. **Clone the repository**:
   ```bash
   git clone https://github.com/Carnesito/viceditor-3.1-en-ready.git
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the application**:
   ```bash
   python main.py
   ```

## Project Structure

- `/core`: Loading, saving, parsing and business logic engines.
- `/ui`: Graphical interface components and map drawing engine.
- `/utils`: Helper functions and automatic backup system.

---

Development version 3.1. Clean and optimized for modular use.
It does not include resources, images, or files protected by Paradox Interactive's intellectual property. It is a tool created by the community for the community.