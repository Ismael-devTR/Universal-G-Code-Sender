# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Universal G-Code Sender (UGS) is a Java-based, cross-platform G-Code sender for CNC machines. It supports GRBL, TinyG, g2core, Smoothieware, and FluidNC controller firmware.

## Build Commands

```bash
# Full build with tests
./mvnw clean install

# Build without tests
./mvnw clean install -DskipTests=true

# Run all tests
./mvnw test

# Run a single test class
./mvnw test -Dtest=TestClassName -pl ugs-core

# Run a single test method
./mvnw test -Dtest=TestClassName#testMethodName -pl ugs-core
```

## Running the Application

```bash
# UGS Platform (NetBeans-based, recommended)
./mvnw install
./mvnw nbm:run-platform -pl ugs-platform/application

# UGS Classic (Swing UI)
./mvnw install
./mvnw exec:java -Dexec.mainClass="com.willwinder.universalgcodesender.MainWindow" -pl ugs-core

# UGS CLI
java -jar ugs-cli/target/ugs-cli-2.0-SNAPSHOT.jar --help
```

## Module Structure

- **ugs-core**: Core backend library shared by all UIs. Contains controller communication, G-code parsing, machine state management, and firmware-specific implementations.
- **ugs-platform**: NetBeans Platform-based modular GUI with 16+ plugins for specific features (DRO, jogging, visualizer, designer, etc.)
- **ugs-classic**: Legacy Swing-based single-window GUI
- **ugs-fx**: Modern JavaFX-based UI
- **ugs-cli**: Command-line interface for headless operation
- **ugs-pendant**: Web-based remote control UI (Angular/Node.js)

## Architecture

The codebase follows a layered architecture with strict separation between backend and frontend:

1. **ugs-core** provides the `IController` interface and `GUIBackend` API that all UIs consume
2. Controller implementations (`GrblController`, `TinyGController`, `G2CoreController`, etc.) handle firmware-specific communication
3. UIs subscribe to events via listener interfaces (`UGSEventDispatcher`)

Key packages in ugs-core (`com.willwinder.universalgcodesender`):
- `communicator/` - Serial/TCP communication handlers
- `gcode/` - G-code parsing and preprocessing
- `firmware/` - Firmware-specific settings and capabilities
- `model/` - Core data models and `GUIBackend`
- `services/` - Jog service, keyboard shortcuts
- `listeners/` - Event notification interfaces

## UI Component Locations

- **DRO (Digital Readout)**: `ugs-platform/ugs-platform-plugin-dro/.../panels/MachineStatusPanel.java`
- **Jog Controller**: `ugs-platform/ugs-platform-plugin-jog/.../jog/JogPanel.java`
- **Overrides Panel**: `ugs-core/src/com/.../uielements/panels/OverridesPanel.java`
- **Localization strings**: `ugs-core/src/com/.../resources/MessagesBundle_*.properties`

## Logs

Application logs are written to: `ugs-platform/application/target/userdir/var/log/messages.log`

## Technology Stack

- Java 17 (OpenJDK Temurin)
- Maven multi-module build
- JUnit 4, Mockito, EasyMock for testing
- JSerialComm/JSSC for serial communication
- JOGL for OpenGL visualization
- NetBeans Platform for modular plugin architecture
