# DMAcquire

DMAcquire is a desktop data acquisition and reporting application designed for engineering laboratory and workshop machine experiments, including computerized air conditioning trainers, heat pump systems, and heat transfer benches.

The application reads streaming numeric serial data from microcontrollers or instrumentation hardware over USB/COM ports, logs real-time readings to CSV, and automatically produces structured PDF project summaries with data interpretation guides.

## Features

- **Automated Serial Port Discovery**: Detects connected COM ports and provides selectable standard baud rates (from 9600 to 115200 baud).
- **Real-Time Data Capture**: Parses tab-separated numeric telemetry streams and displays live readings in a clean tabular view.
- **Structured CSV Logging**: Automatically separates and records experiment sessions per baud rate with standard headers and timestamps.
- **Automated PDF Experiment Reports**: Generates professional PDF summaries containing run parameters, statistical aggregates (min, max, mean, standard deviation), and machine-specific engineering guides.
- **Built-in Machine Guides**: Includes embedded interpretation reference guides for:
  - Air Conditioning Trainer with Heat Pump (Computerized)
  - Air Conditioning Trainer (Computerized)
  - Heat Transfer Bench
- **Seamless Windows Integration**: Packaged with a modern liquid-styled installer featuring Windows 11 Fluent and Dynamic Dark Mode support, `.dma` file associations, and clean uninstallation.

## System Requirements

- **Operating System**: Windows 10 or Windows 11 (64-bit)
- **Interface**: USB-to-UART / Serial connection (e.g. CH340, CP2102, FTDI, Arduino)
- **Hardware Protocol**: Devices should stream tab-separated numbers per line:
  ```text
  23.5    120    0.42
  ```

## Installation

### Windows Installer (Recommended)
Download and run the installer from the `dist/` folder or releases:
```text
dist/DMAcquire-1.0.0-Setup.exe
```
Follow the on-screen wizard to install DMAcquire to your system, create desktop shortcuts, and register file associations.

### Running from Source
If running directly from Python source:

1. Ensure Python 3.10+ is installed.
2. Install required dependencies:
   ```bash
   pip install pyserial reportlab pillow
   ```
3. Launch the application:
   ```bash
   python app.py
   ```

## Building

### Building the Executable (PyInstaller)
To generate the standalone executable using the bundled PyInstaller specification:
```bash
pyinstaller DMAcquire.spec
```
The output binary will be generated at `dist/DMAcquire.exe`.

### Compiling the Inno Setup Installer
To build the modern liquid-styled Windows installer:

1. Ensure [Inno Setup 6](https://jrsoftware.org/isdl.php) (version 6.6 or later) is installed.
2. Run the build script:
   ```cmd
   installer\build_installer.bat
   ```
   Or using PowerShell:
   ```powershell
   .\installer\build_installer.ps1
   ```
   Or compile directly with the Inno Setup command-line compiler:
   ```cmd
   iscc installer\DMAcquire.iss
   ```
The output installer `DMAcquire-1.0.0-Setup.exe` will be generated in `dist/`.

## Project Structure

```text
DMAcquire/
├── app.py                      # Main application source code
├── DMAcquire.spec              # PyInstaller build specification
├── DMAcquire.iss               # Root Inno Setup installer script
├── app_icon.ico                # Application icon
├── LOGO ICON.png               # Organization branding asset
├── installer/                  # Installer configuration and assets
│   ├── DMAcquire.iss           # Primary Inno Setup specification
│   ├── build_assets.py         # Liquid style visual asset generator
│   ├── build_installer.bat     # Windows batch installer build script
│   ├── build_installer.ps1     # PowerShell installer build script
│   └── assets/                 # Multi-resolution liquid theme bitmaps & icons
├── dist/                       # Output binaries and setup executables
│   ├── DMAcquire.exe           # Standalone Windows executable
│   └── DMAcquire-1.0.0-Setup.exe # Windows installer
├── .gitignore                  # Git ignore rules
└── README.md                   # Project documentation
```

## Publisher & Support

- **Organization**: FIKRAFORGE / Swahili DMakers
- **Website**: [https://www.fikraforge.com](https://www.fikraforge.com)
- **Email**: info@swahilidmakers.co.tz

Copyright (C) 2026 FIKRAFORGE. All rights reserved.
