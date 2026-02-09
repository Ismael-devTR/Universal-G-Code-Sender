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
import com.willwinder.universalgcodesender.model.UnitUtils;
import org.junit.Test;

import static org.junit.Assert.*;

public class JobRecoveryServiceTest {

    @Test
    public void testJobRecoveryStateIsValid() {
        // Empty state should be invalid
        JobRecoveryState state = new JobRecoveryState();
        assertFalse(state.isValid());

        // State with null file path should be invalid
        state.setLastCompletedLine(10);
        state.setTotalLines(100);
        assertFalse(state.isValid());

        // State with empty file path should be invalid
        state.setGcodeFilePath("");
        assertFalse(state.isValid());

        // State with zero completed lines should be invalid
        state.setGcodeFilePath("/path/to/file.gcode");
        state.setLastCompletedLine(0);
        assertFalse(state.isValid());

        // Complete state should be valid
        state.setLastCompletedLine(10);
        state.setTotalLines(100);
        assertTrue(state.isValid());
    }

    @Test
    public void testJobRecoveryStateProgress() {
        JobRecoveryState state = new JobRecoveryState();

        // Zero total lines should return 0 progress
        state.setTotalLines(0);
        state.setLastCompletedLine(50);
        assertEquals(0, state.getProgressPercent(), 0.001);

        // Normal case
        state.setTotalLines(100);
        state.setLastCompletedLine(50);
        assertEquals(50.0, state.getProgressPercent(), 0.001);

        // Edge case: 100%
        state.setLastCompletedLine(100);
        assertEquals(100.0, state.getProgressPercent(), 0.001);

        // Edge case: very small progress
        state.setTotalLines(1000);
        state.setLastCompletedLine(1);
        assertEquals(0.1, state.getProgressPercent(), 0.001);
    }

    @Test
    public void testJobRecoveryStateConstructor() {
        Position workPosition = new Position(10.5, 20.3, 5.0, UnitUtils.Units.MM);

        JobRecoveryState state = new JobRecoveryState(
                "/path/to/file.gcode",
                50,
                100,
                workPosition,
                "GRBL",
                "/dev/ttyUSB0",
                "115200"
        );

        assertEquals("/path/to/file.gcode", state.getGcodeFilePath());
        assertEquals(50, state.getLastCompletedLine());
        assertEquals(100, state.getTotalLines());
        assertEquals(workPosition, state.getWorkPosition());
        assertEquals("GRBL", state.getFirmwareVersion());
        assertEquals("/dev/ttyUSB0", state.getPort());
        assertEquals("115200", state.getBaudRate());
        assertTrue(state.getTimestamp() > 0);
        assertTrue(state.isValid());
        assertEquals(50.0, state.getProgressPercent(), 0.001);
    }

    @Test
    public void testJobRecoveryStateToString() {
        Position workPosition = new Position(10.5, 20.3, 5.0, UnitUtils.Units.MM);

        JobRecoveryState state = new JobRecoveryState(
                "/path/to/file.gcode",
                50,
                100,
                workPosition,
                "GRBL",
                "/dev/ttyUSB0",
                "115200"
        );

        String str = state.toString();
        assertTrue(str.contains("file.gcode"));
        assertTrue(str.contains("50/100"));
        assertTrue(str.contains("50.0%"));
    }
}
