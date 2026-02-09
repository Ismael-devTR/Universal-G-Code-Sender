/*
    Copyright 2024 Will Winder

    This file is part of Universal Gcode Sender (UGS).

    UGS is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    UGS is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with UGS.  If not, see <http://www.gnu.org/licenses/>.
 */
package com.willwinder.universalgcodesender.services;

import com.willwinder.universalgcodesender.model.Position;

/**
 * Holds the state of an interrupted job for recovery purposes.
 * This is persisted to disk during job execution and used to resume
 * after power loss or application crash.
 *
 * @author Will Winder
 */
public class JobRecoveryState {
    /**
     * The absolute path to the G-code file being executed
     */
    private String gcodeFilePath;

    /**
     * The last line number that was successfully completed
     */
    private int lastCompletedLine;

    /**
     * The total number of lines in the file (for progress calculation)
     */
    private int totalLines;

    /**
     * The work position at the last checkpoint
     */
    private Position workPosition;

    /**
     * Timestamp when the checkpoint was saved (epoch milliseconds)
     */
    private long timestamp;

    /**
     * The firmware type (GRBL, TinyG, etc.) that was connected
     */
    private String firmwareVersion;

    /**
     * The serial port that was in use
     */
    private String port;

    /**
     * The baud rate that was in use
     */
    private String baudRate;

    public JobRecoveryState() {
        // Default constructor for JSON serialization
    }

    public JobRecoveryState(String gcodeFilePath, int lastCompletedLine, int totalLines,
                           Position workPosition, String firmwareVersion, String port, String baudRate) {
        this.gcodeFilePath = gcodeFilePath;
        this.lastCompletedLine = lastCompletedLine;
        this.totalLines = totalLines;
        this.workPosition = workPosition;
        this.timestamp = System.currentTimeMillis();
        this.firmwareVersion = firmwareVersion;
        this.port = port;
        this.baudRate = baudRate;
    }

    public String getGcodeFilePath() {
        return gcodeFilePath;
    }

    public void setGcodeFilePath(String gcodeFilePath) {
        this.gcodeFilePath = gcodeFilePath;
    }

    public int getLastCompletedLine() {
        return lastCompletedLine;
    }

    public void setLastCompletedLine(int lastCompletedLine) {
        this.lastCompletedLine = lastCompletedLine;
    }

    public int getTotalLines() {
        return totalLines;
    }

    public void setTotalLines(int totalLines) {
        this.totalLines = totalLines;
    }

    public Position getWorkPosition() {
        return workPosition;
    }

    public void setWorkPosition(Position workPosition) {
        this.workPosition = workPosition;
    }

    public long getTimestamp() {
        return timestamp;
    }

    public void setTimestamp(long timestamp) {
        this.timestamp = timestamp;
    }

    public String getFirmwareVersion() {
        return firmwareVersion;
    }

    public void setFirmwareVersion(String firmwareVersion) {
        this.firmwareVersion = firmwareVersion;
    }

    public String getPort() {
        return port;
    }

    public void setPort(String port) {
        this.port = port;
    }

    public String getBaudRate() {
        return baudRate;
    }

    public void setBaudRate(String baudRate) {
        this.baudRate = baudRate;
    }

    /**
     * Returns the progress percentage (0-100) based on completed lines
     */
    public double getProgressPercent() {
        if (totalLines <= 0) {
            return 0;
        }
        return (lastCompletedLine * 100.0) / totalLines;
    }

    /**
     * Checks if this recovery state is valid for resumption
     */
    public boolean isValid() {
        return gcodeFilePath != null && !gcodeFilePath.isEmpty()
                && lastCompletedLine > 0
                && totalLines > 0;
    }

    @Override
    public String toString() {
        return String.format("JobRecoveryState{file='%s', line=%d/%d (%.1f%%), pos=%s}",
                gcodeFilePath, lastCompletedLine, totalLines, getProgressPercent(), workPosition);
    }
}
