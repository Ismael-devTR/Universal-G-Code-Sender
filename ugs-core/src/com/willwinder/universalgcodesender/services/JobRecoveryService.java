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

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.willwinder.universalgcodesender.listeners.ControllerListener;
import com.willwinder.universalgcodesender.listeners.ControllerStatus;
import com.willwinder.universalgcodesender.listeners.UGSEventListener;
import com.willwinder.universalgcodesender.model.Alarm;
import com.willwinder.universalgcodesender.model.BackendAPI;
import com.willwinder.universalgcodesender.model.Position;
import com.willwinder.universalgcodesender.model.UGSEvent;
import com.willwinder.universalgcodesender.listeners.ControllerState;
import com.willwinder.universalgcodesender.model.events.ControllerStateEvent;
import com.willwinder.universalgcodesender.model.events.FileState;
import com.willwinder.universalgcodesender.model.events.FileStateEvent;
import com.willwinder.universalgcodesender.types.GcodeCommand;
import com.willwinder.universalgcodesender.utils.SettingsFactory;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Level;
import java.util.logging.Logger;

/**
 * Service that handles job recovery after power loss or application crash.
 * Saves checkpoints during job execution that can be used to resume the job.
 *
 * Features:
 * - Automatically saves checkpoints every N completed lines
 * - Clears checkpoint when job completes successfully
 * - Provides recovery state for resuming interrupted jobs
 * - Integrates with RunFromService for actual resumption
 *
 * @author Will Winder
 */
public class JobRecoveryService implements ControllerListener, UGSEventListener {
    private static final Logger logger = Logger.getLogger(JobRecoveryService.class.getName());
    private static final String RECOVERY_FILENAME = "job_recovery.json";
    private static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();

    /**
     * How often to save checkpoints (every N completed lines)
     */
    private static final int CHECKPOINT_INTERVAL = 10;

    private final BackendAPI backend;
    private final AtomicInteger completedLinesCount = new AtomicInteger(0);
    private final AtomicInteger lastCheckpointLine = new AtomicInteger(0);

    private volatile boolean isStreaming = false;
    private volatile String currentFilePath = null;
    private volatile int totalLines = 0;
    private volatile boolean registeredWithController = false;

    public JobRecoveryService(BackendAPI backend) {
        this.backend = backend;
        backend.addUGSEventListener(this);
    }

    /**
     * Gets the recovery file location in the UGS settings directory
     */
    private static File getRecoveryFile() {
        return new File(SettingsFactory.getSettingsDirectory(), RECOVERY_FILENAME);
    }

    /**
     * Checks if there is a pending job recovery available
     */
    public boolean hasRecoveryState() {
        File recoveryFile = getRecoveryFile();
        if (!recoveryFile.exists()) {
            return false;
        }

        Optional<JobRecoveryState> state = loadRecoveryState();
        return state.isPresent() && state.get().isValid();
    }

    /**
     * Loads the recovery state from disk if available
     */
    public Optional<JobRecoveryState> loadRecoveryState() {
        File recoveryFile = getRecoveryFile();
        if (!recoveryFile.exists()) {
            return Optional.empty();
        }

        try (Reader reader = new InputStreamReader(new FileInputStream(recoveryFile), StandardCharsets.UTF_8)) {
            JobRecoveryState state = GSON.fromJson(reader, JobRecoveryState.class);
            if (state != null && state.isValid()) {
                // Verify the file still exists
                File gcodeFile = new File(state.getGcodeFilePath());
                if (gcodeFile.exists()) {
                    logger.info("Found valid recovery state: " + state);
                    return Optional.of(state);
                } else {
                    logger.warning("Recovery file references missing G-code file: " + state.getGcodeFilePath());
                    clearRecoveryState();
                }
            }
        } catch (Exception e) {
            logger.log(Level.WARNING, "Failed to load recovery state", e);
        }

        return Optional.empty();
    }

    /**
     * Saves a checkpoint of the current job state
     */
    private void saveCheckpoint(int lineNumber) {
        if (!isStreaming || currentFilePath == null) {
            return;
        }

        try {
            Position workPosition = backend.getWorkPosition();
            String firmware = backend.getSettings().getFirmwareVersion();
            String port = backend.getSettings().getPort();
            String baudRate = backend.getSettings().getPortRate();

            JobRecoveryState state = new JobRecoveryState(
                    currentFilePath,
                    lineNumber,
                    totalLines,
                    workPosition,
                    firmware,
                    port,
                    baudRate
            );

            saveRecoveryState(state);
            lastCheckpointLine.set(lineNumber);
            logger.fine("Saved checkpoint at line " + lineNumber);
        } catch (Exception e) {
            logger.log(Level.WARNING, "Failed to save checkpoint", e);
        }
    }

    /**
     * Saves the recovery state to disk
     */
    private void saveRecoveryState(JobRecoveryState state) {
        File recoveryFile = getRecoveryFile();
        try (Writer writer = new OutputStreamWriter(new FileOutputStream(recoveryFile), StandardCharsets.UTF_8)) {
            GSON.toJson(state, writer);
        } catch (IOException e) {
            logger.log(Level.SEVERE, "Failed to save recovery state", e);
        }
    }

    /**
     * Clears the recovery state (called when job completes successfully)
     */
    public void clearRecoveryState() {
        File recoveryFile = getRecoveryFile();
        if (recoveryFile.exists()) {
            if (recoveryFile.delete()) {
                logger.info("Cleared recovery state");
            } else {
                logger.warning("Failed to delete recovery file");
            }
        }
        resetCounters();
    }

    /**
     * Resets internal counters for a new job
     */
    private void resetCounters() {
        completedLinesCount.set(0);
        lastCheckpointLine.set(0);
        isStreaming = false;
        currentFilePath = null;
        totalLines = 0;
    }

    // ============ UGSEventListener Implementation ============

    @Override
    public void UGSEvent(UGSEvent evt) {
        if (evt instanceof ControllerStateEvent) {
            ControllerStateEvent stateEvent = (ControllerStateEvent) evt;
            if (stateEvent.getState() != ControllerState.DISCONNECTED && !registeredWithController) {
                if (backend.getController() != null) {
                    backend.getController().addListener(this);
                    registeredWithController = true;
                    logger.info("Registered as controller listener");
                }
            } else if (stateEvent.getState() == ControllerState.DISCONNECTED) {
                registeredWithController = false;
            }
        }
        if (evt instanceof FileStateEvent) {
            FileStateEvent fileEvent = (FileStateEvent) evt;
            handleFileStateEvent(fileEvent.getFileState());
        }
    }

    private void handleFileStateEvent(FileState state) {
        switch (state) {
            case FILE_LOADED:
                // Store file info when loaded
                if (backend.getGcodeFile() != null) {
                    currentFilePath = backend.getGcodeFile().getAbsolutePath();
                    totalLines = (int) Math.min(backend.getNumRows(), Integer.MAX_VALUE);
                    logger.info("File loaded for recovery tracking: " + currentFilePath + " (" + totalLines + " lines)");
                }
                break;

            case FILE_STREAM_COMPLETE:
                // Job completed successfully - clear recovery state
                logger.info("Job completed successfully, clearing recovery state");
                clearRecoveryState();
                break;

            case FILE_UNLOADED:
                resetCounters();
                break;

            default:
                break;
        }
    }

    // ============ ControllerListener Implementation ============

    @Override
    public void streamStarted() {
        isStreaming = true;
        completedLinesCount.set(0);
        lastCheckpointLine.set(0);
        logger.info("Stream started, recovery tracking enabled");
    }

    @Override
    public void streamCanceled() {
        // Keep the checkpoint - user might want to resume later
        isStreaming = false;
        logger.info("Stream canceled, recovery state preserved");
    }

    @Override
    public void streamPaused() {
        // Save checkpoint immediately when paused
        if (completedLinesCount.get() > 0) {
            saveCheckpoint(completedLinesCount.get());
        }
    }

    @Override
    public void streamResumed() {
        // No action needed
    }

    @Override
    public void streamComplete() {
        // Clear recovery state on successful completion
        clearRecoveryState();
    }

    @Override
    public void commandSkipped(GcodeCommand command) {
        // Count skipped as completed for progress tracking
        int completed = completedLinesCount.incrementAndGet();
        checkAndSaveCheckpoint(completed, command);
    }

    @Override
    public void commandSent(GcodeCommand command) {
        // No action needed - we track on completion
    }

    @Override
    public void commandComplete(GcodeCommand command) {
        int completed = completedLinesCount.incrementAndGet();
        checkAndSaveCheckpoint(completed, command);
    }

    /**
     * Checks if we should save a checkpoint based on the interval
     */
    private void checkAndSaveCheckpoint(int completedCount, GcodeCommand command) {
        // Save checkpoint every CHECKPOINT_INTERVAL lines
        int lastCheckpoint = lastCheckpointLine.get();
        if (completedCount - lastCheckpoint >= CHECKPOINT_INTERVAL) {
            // Use the command number from the command if available, otherwise use completed count
            int lineNumber = command.getCommandNumber() > 0 ? command.getCommandNumber() : completedCount;
            saveCheckpoint(lineNumber);
        }
    }

    @Override
    public void receivedAlarm(Alarm alarm) {
        // Save checkpoint on alarm - machine stopped unexpectedly
        if (isStreaming && completedLinesCount.get() > 0) {
            saveCheckpoint(completedLinesCount.get());
            logger.warning("Alarm received, checkpoint saved: " + alarm);
        }
    }

    @Override
    public void probeCoordinates(Position p) {
        // No action needed
    }

    @Override
    public void statusStringListener(ControllerStatus status) {
        // No action needed - we don't need to track status updates
    }
}
