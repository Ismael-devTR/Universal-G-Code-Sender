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
package com.willwinder.ugs.nbp.core.lifecycle;

import com.willwinder.ugs.nbp.lib.lookup.CentralLookup;
import com.willwinder.universalgcodesender.model.BackendAPI;
import com.willwinder.universalgcodesender.services.JobRecoveryService;
import com.willwinder.universalgcodesender.services.JobRecoveryState;
import com.willwinder.universalgcodesender.services.RunFromService;
import org.openide.modules.OnStart;
import org.openide.windows.WindowManager;

import javax.swing.*;
import java.awt.*;
import java.io.File;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Optional;
import java.util.logging.Level;
import java.util.logging.Logger;

/**
 * Checks for interrupted job state on startup and offers to resume.
 *
 * @author Will Winder
 */
@OnStart
public class JobRecoveryStartup implements Runnable {
    private static final Logger logger = Logger.getLogger(JobRecoveryStartup.class.getName());

    @Override
    public void run() {
        // Wait for UI to be ready before showing dialog
        WindowManager.getDefault().invokeWhenUIReady(this::checkForRecovery);
    }

    private void checkForRecovery() {
        JobRecoveryService recoveryService = CentralLookup.getDefault().lookup(JobRecoveryService.class);
        if (recoveryService == null) {
            logger.warning("JobRecoveryService not found in lookup");
            return;
        }

        Optional<JobRecoveryState> recoveryState = recoveryService.loadRecoveryState();
        if (recoveryState.isEmpty()) {
            return;
        }

        JobRecoveryState state = recoveryState.get();
        logger.info("Found recovery state: " + state);

        // Show recovery dialog on EDT
        SwingUtilities.invokeLater(() -> showRecoveryDialog(state, recoveryService));
    }

    private void showRecoveryDialog(JobRecoveryState state, JobRecoveryService recoveryService) {
        String fileName = new File(state.getGcodeFilePath()).getName();
        String timestamp = new SimpleDateFormat("yyyy-MM-dd HH:mm:ss")
                .format(new Date(state.getTimestamp()));

        String message = String.format(
                "<html><body style='width: 350px'>" +
                "<h3>Interrupted Job Detected</h3>" +
                "<p>An interrupted job was found from a previous session:</p>" +
                "<table>" +
                "<tr><td><b>File:</b></td><td>%s</td></tr>" +
                "<tr><td><b>Progress:</b></td><td>Line %d of %d (%.1f%%)</td></tr>" +
                "<tr><td><b>Last checkpoint:</b></td><td>%s</td></tr>" +
                "<tr><td><b>Position:</b></td><td>%s</td></tr>" +
                "</table>" +
                "<br><p>Would you like to resume this job?</p>" +
                "</body></html>",
                fileName,
                state.getLastCompletedLine(),
                state.getTotalLines(),
                state.getProgressPercent(),
                timestamp,
                formatPosition(state)
        );

        Object[] options = {"Resume Job", "Start Fresh", "Dismiss"};

        int result = JOptionPane.showOptionDialog(
                WindowManager.getDefault().getMainWindow(),
                message,
                "Job Recovery",
                JOptionPane.YES_NO_CANCEL_OPTION,
                JOptionPane.QUESTION_MESSAGE,
                null,
                options,
                options[0]
        );

        switch (result) {
            case JOptionPane.YES_OPTION: // Resume Job
                resumeJob(state);
                break;
            case JOptionPane.NO_OPTION: // Start Fresh
                recoveryService.clearRecoveryState();
                break;
            case JOptionPane.CANCEL_OPTION: // Dismiss
            default:
                // Keep the recovery state for later
                break;
        }
    }

    private String formatPosition(JobRecoveryState state) {
        if (state.getWorkPosition() == null) {
            return "Unknown";
        }
        return String.format("X:%.3f Y:%.3f Z:%.3f",
                state.getWorkPosition().getX(),
                state.getWorkPosition().getY(),
                state.getWorkPosition().getZ());
    }

    private void resumeJob(JobRecoveryState state) {
        try {
            BackendAPI backend = CentralLookup.getDefault().lookup(BackendAPI.class);
            RunFromService runFromService = CentralLookup.getDefault().lookup(RunFromService.class);

            if (backend == null || runFromService == null) {
                showError("Required services not available");
                return;
            }

            // Load the G-code file
            File gcodeFile = new File(state.getGcodeFilePath());
            if (!gcodeFile.exists()) {
                showError("G-code file no longer exists: " + state.getGcodeFilePath());
                CentralLookup.getDefault().lookup(JobRecoveryService.class).clearRecoveryState();
                return;
            }

            backend.setGcodeFile(gcodeFile);

            // Set the run-from line (start from the line after the last completed one)
            runFromService.runFromLine(state.getLastCompletedLine() + 1);

            // Show success message with instructions
            String message = String.format(
                    "<html><body style='width: 300px'>" +
                    "<h3>Job Loaded for Recovery</h3>" +
                    "<p>The file has been loaded and will resume from line %d.</p>" +
                    "<p><b>Important:</b></p>" +
                    "<ol>" +
                    "<li>Connect to your machine</li>" +
                    "<li>Verify the machine is at the correct position or home it</li>" +
                    "<li>Press Send to start from line %d</li>" +
                    "</ol>" +
                    "<p><i>The first move will return to the work position before resuming.</i></p>" +
                    "</body></html>",
                    state.getLastCompletedLine() + 1,
                    state.getLastCompletedLine() + 1
            );

            JOptionPane.showMessageDialog(
                    WindowManager.getDefault().getMainWindow(),
                    message,
                    "Ready to Resume",
                    JOptionPane.INFORMATION_MESSAGE
            );

        } catch (Exception e) {
            logger.log(Level.SEVERE, "Failed to resume job", e);
            showError("Failed to load job for recovery: " + e.getMessage());
        }
    }

    private void showError(String message) {
        JOptionPane.showMessageDialog(
                WindowManager.getDefault().getMainWindow(),
                message,
                "Recovery Error",
                JOptionPane.ERROR_MESSAGE
        );
    }
}
