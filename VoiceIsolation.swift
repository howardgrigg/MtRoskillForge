#!/usr/bin/env swift

import Foundation
import AudioToolbox
import AVFoundation
import Accelerate


class VoiceIsolationProcessor {
    private let audioUnitSubType: UInt32 = 0x766f6973 // 'vois' - AUSoundIsolation
    private var monoOutput: Bool = false
    
    func processAudioFile(inputPath: String, outputPath: String, monoOutput: Bool = false) -> Bool {
        self.monoOutput = monoOutput
        print("🎤 Processing audio file with Voice Isolation...")
        print("   Input: \(inputPath)")
        print("   Output: \(outputPath)")
        
        guard FileManager.default.fileExists(atPath: inputPath) else {
            print("❌ Input file not found: \(inputPath)")
            return false
        }
        
        guard let audioFile = loadAudioFile(path: inputPath) else {
            print("❌ Failed to load audio file")
            return false
        }
        
        var auDesc = AudioComponentDescription(
            componentType: kAudioUnitType_Effect,
            componentSubType: audioUnitSubType,
            componentManufacturer: kAudioUnitManufacturer_Apple,
            componentFlags: 0,
            componentFlagsMask: 0
        )
        
        return processWithAudioUnit(audioFile: audioFile, auDesc: &auDesc, outputPath: outputPath)
    }
    
    private func loadAudioFile(path: String) -> AVAudioFile? {
        do {
            let url = URL(fileURLWithPath: path)
            let audioFile = try AVAudioFile(forReading: url)
            print("✅ Loaded audio file: \(audioFile.length) frames, \(audioFile.fileFormat.sampleRate) Hz")
            return audioFile
        } catch {
            print("❌ Failed to load audio file: \(error)")
            return nil
        }
    }
    
    private func processWithAudioUnit(audioFile: AVAudioFile, auDesc: inout AudioComponentDescription, outputPath: String) -> Bool {
        do {
            var audioUnit: AudioUnit?
            guard let component = AudioComponentFindNext(nil, &auDesc) else {
                print("❌ Could not find Audio Unit component")
                return false
            }
            
            var status = AudioComponentInstanceNew(component, &audioUnit)
            guard status == noErr, let au = audioUnit else {
                print("❌ Could not create Audio Unit instance")
                return false
            }
            
            let format = audioFile.processingFormat
            var streamFormat = format.streamDescription.pointee
            
            var maxFrames: UInt32 = 4096
            AudioUnitSetProperty(au,
                                 kAudioUnitProperty_MaximumFramesPerSlice,
                                 kAudioUnitScope_Global,
                                 0,
                                 &maxFrames,
                                 UInt32(MemoryLayout<UInt32>.size))
            
            status = AudioUnitSetProperty(au,
                                         kAudioUnitProperty_StreamFormat,
                                         kAudioUnitScope_Input,
                                         0,
                                         &streamFormat,
                                         UInt32(MemoryLayout<AudioStreamBasicDescription>.size))
            guard status == noErr else {
                print("❌ Could not set input format: \(status)")
                AudioComponentInstanceDispose(au)
                return false
            }
            
            status = AudioUnitSetProperty(au,
                                         kAudioUnitProperty_StreamFormat,
                                         kAudioUnitScope_Output,
                                         0,
                                         &streamFormat,
                                         UInt32(MemoryLayout<AudioStreamBasicDescription>.size))
            guard status == noErr else {
                print("❌ Could not set output format: \(status)")
                AudioComponentInstanceDispose(au)
                return false
            }
            
            // Set AUSoundIsolation parameters
            AudioUnitSetParameter(au, 0, kAudioUnitScope_Global, 0, 100.0, 0) // WetDryMixPercent
            
            AudioUnitSetParameter(au, 95782, kAudioUnitScope_Global, 0, 1.0, 0) // Use tuning mode
            AudioUnitSetParameter(au, 95783, kAudioUnitScope_Global, 0, 1.0, 0) // Tuning mode
            
            status = AudioUnitInitialize(au)
            guard status == noErr else {
                print("❌ Could not initialize Audio Unit: \(status)")
                AudioComponentInstanceDispose(au)
                return false
            }
            
            print("✅ AUSoundIsolation configured")
            
            let success = processOfflineWithAudioUnit(audioUnit: au, audioFile: audioFile, outputPath: outputPath)
            
            AudioUnitUninitialize(au)
            AudioComponentInstanceDispose(au)
            
            return success
            
        }
    }
    
    private func processOfflineWithAudioUnit(audioUnit: AudioUnit, audioFile: AVAudioFile, outputPath: String) -> Bool {
        do {
            let outputURL = URL(fileURLWithPath: outputPath)
            
            // Create output format (mono if requested, otherwise same as input)
            var outputSettings = audioFile.processingFormat.settings
            if monoOutput {
                outputSettings[AVNumberOfChannelsKey] = 1
                print("🔀 Converting to mono output")
            }
            
            let outputFile = try AVAudioFile(forWriting: outputURL, settings: outputSettings)
            
            let frameCount: AVAudioFrameCount = 4096
            let format = audioFile.processingFormat
            
            // Create output format for buffers
            let outputFormat = monoOutput ? 
                AVAudioFormat(standardFormatWithSampleRate: format.sampleRate, channels: 1)! : 
                format
            
            guard let inputBuffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: frameCount),
                  let outputBuffer = AVAudioPCMBuffer(pcmFormat: outputFormat, frameCapacity: frameCount) else {
                print("❌ Could not create buffers")
                return false
            }
            
            var totalFrames: AVAudioFrameCount = 0
            let fileLength = AVAudioFrameCount(audioFile.length)
            
            print("🚀 Processing \(fileLength) frames at maximum speed...")
            let startTime = Date()
            var lastProgressUpdate = 0
            
            audioFile.framePosition = 0
            
            while totalFrames < fileLength {
                let framesToRead = min(frameCount, fileLength - totalFrames)
                inputBuffer.frameLength = framesToRead
                
                try audioFile.read(into: inputBuffer, frameCount: framesToRead)
                if inputBuffer.frameLength == 0 {
                    break
                }
                
                outputBuffer.frameLength = inputBuffer.frameLength
                
                // Setup render callback to feed inputBuffer to the Audio Unit
                let inputProc: AURenderCallback = { (inRefCon, ioActionFlags, inTimeStamp, inBusNumber, inNumberFrames, ioData) -> OSStatus in
                    guard let ioData = ioData else { return -1 }
                    
                    let inputBL = inRefCon.assumingMemoryBound(to: AudioBufferList.self)
                    
                    // Wrap usage in withUnsafePointer to get valid pointer lifetime
                    return withUnsafePointer(to: &inputBL.pointee.mBuffers) { buffersPtr in
                        let inputBuffers = UnsafeBufferPointer<AudioBuffer>(
                            start: buffersPtr,
                            count: Int(inputBL.pointee.mNumberBuffers)
                        )
                        
                        return withUnsafeMutablePointer(to: &ioData.pointee.mBuffers) { outBuffersPtr in
                            let outputBuffers = UnsafeMutableBufferPointer<AudioBuffer>(
                                start: outBuffersPtr,
                                count: Int(ioData.pointee.mNumberBuffers)
                            )
                            
                            for i in 0..<min(inputBuffers.count, outputBuffers.count) {
                                outputBuffers[i].mData = inputBuffers[i].mData
                                outputBuffers[i].mDataByteSize = inputBuffers[i].mDataByteSize
                            }
                            return noErr
                        }
                    }
                }


                
                var callbackStruct = AURenderCallbackStruct(
                    inputProc: inputProc,
                    inputProcRefCon: UnsafeMutableRawPointer(mutating: inputBuffer.audioBufferList)
                )
                
                let setCallbackStatus = AudioUnitSetProperty(audioUnit,
                                                             kAudioUnitProperty_SetRenderCallback,
                                                             kAudioUnitScope_Input,
                                                             0,
                                                             &callbackStruct,
                                                             UInt32(MemoryLayout<AURenderCallbackStruct>.size))
                
                if setCallbackStatus != noErr {
                    print("❌ Could not set callback: \(setCallbackStatus)")
                    return false
                }
                
                var renderFlags = AudioUnitRenderActionFlags()
                var timeStamp = AudioTimeStamp()
                timeStamp.mSampleTime = Float64(totalFrames)
                timeStamp.mFlags = .sampleTimeValid
                
                let outputBufferList = outputBuffer.mutableAudioBufferList
                
                let renderStatus = AudioUnitRender(audioUnit,
                                                   &renderFlags,
                                                   &timeStamp,
                                                   0,
                                                   inputBuffer.frameLength,
                                                   outputBufferList)
                
                if renderStatus != noErr {
                    print("❌ Render failed: \(renderStatus)")
                    return false
                }
                
                // Convert to mono if requested
                if monoOutput && format.channelCount > 1 {
                    convertToMono(inputBuffer: outputBuffer, outputBuffer: outputBuffer)
                }
                
                try outputFile.write(from: outputBuffer)
                
                totalFrames += inputBuffer.frameLength
                
                // Update progress bar every 1% and only if it's a new percentage
                let progressPercent = Int((Float(totalFrames) / Float(fileLength)) * 100)
                let shouldUpdate = (progressPercent != lastProgressUpdate) || totalFrames == fileLength
                
                if shouldUpdate {
                    lastProgressUpdate = progressPercent
                    let elapsed = Date().timeIntervalSince(startTime)
                    let progressRatio = Double(totalFrames) / Double(fileLength)
                    let estimatedTotalTime = elapsed / progressRatio
                    let timeRemaining = max(0, estimatedTotalTime - elapsed)
                    
                    // Build progress bar (30 chars width)
                    let barWidth = 30
                    let filledLength = Int(Double(barWidth) * progressRatio)
                    let bar = String(repeating: "=", count: filledLength) + String(repeating: " ", count: barWidth - filledLength)
                    
                    // Format time remaining
                    let minutes = Int(timeRemaining) / 60
                    let seconds = Int(timeRemaining) % 60
                    
                    // Use \r to return to beginning of line and overwrite
                    let progressLine = String(format: "\r[%@] %3d%% ETA %02d:%02d", bar, progressPercent, minutes, seconds)
                    print(progressLine, terminator: "")
                    fflush(stdout)
                }
            }
            
            // New line after progress completion and final summary
            print()
            let elapsed = Date().timeIntervalSince(startTime)
            let speedup = (Double(fileLength) / Double(format.sampleRate)) / elapsed
            
            print("✅ Processing complete!")
            print("   Processed: \(totalFrames) frames")
            print("   Time: \(String(format: "%.1f", elapsed))s")
            print("   Speed: \(String(format: "%.1fx", speedup)) realtime")
            
            return true
            
        } catch {
            print("❌ Offline processing error: \(error)")
            return false
        }
    }
    
    private func convertToMono(inputBuffer: AVAudioPCMBuffer, outputBuffer: AVAudioPCMBuffer) {
        let frameCount = Int(inputBuffer.frameLength)
        let inputChannelCount = Int(inputBuffer.format.channelCount)
        
        guard inputChannelCount > 1,
              let inputData = inputBuffer.floatChannelData,
              let outputData = outputBuffer.floatChannelData else {
            return
        }
        
        // Mix all input channels down to mono (take right channel if AUSoundIsolation puts voice there)
        let rightChannelIndex = min(1, inputChannelCount - 1)
        let rightChannel = inputData[rightChannelIndex]
        let monoChannel = outputData[0]
        
        // Copy right channel to mono output
        memcpy(monoChannel, rightChannel, frameCount * MemoryLayout<Float>.size)
        
        outputBuffer.frameLength = inputBuffer.frameLength
    }


    
    private func writeProcessedAudio(buffers: [AVAudioPCMBuffer], format: AVAudioFormat, outputPath: String) -> Bool {
        do {
            let outputURL = URL(fileURLWithPath: outputPath)
            
            // Create output file
            let outputFile = try AVAudioFile(forWriting: outputURL, settings: format.settings)
            
            // Write all buffers
            for buffer in buffers {
                try outputFile.write(from: buffer)
            }
            
            print("✅ Processed audio written to: \(outputPath)")
            return true
            
        } catch {
            print("❌ Failed to write output file: \(error)")
            return false
        }
    }
    
    private func processWithFallback(inputPath: String, outputPath: String) -> Bool {
        print("🔧 Using fallback processing (copying input to output)")
        
        do {
            let inputURL = URL(fileURLWithPath: inputPath)
            let outputURL = URL(fileURLWithPath: outputPath)
            
            // Simple copy as fallback
            try FileManager.default.copyItem(at: inputURL, to: outputURL)
            print("✅ Fallback processing completed")
            return true
            
        } catch {
            print("❌ Fallback processing failed: \(error)")
            return false
        }
    }
    
    // Helper method to copy AVAudioPCMBuffer
    private func copyBuffer(_ buffer: AVAudioPCMBuffer) -> AVAudioPCMBuffer? {
        guard let copy = AVAudioPCMBuffer(pcmFormat: buffer.format, frameCapacity: buffer.frameCapacity) else {
            return nil
        }
        
        copy.frameLength = buffer.frameLength
        
        for channel in 0..<Int(buffer.format.channelCount) {
            let sourcePointer = buffer.floatChannelData?[channel]
            let destPointer = copy.floatChannelData?[channel]
            memcpy(destPointer, sourcePointer, Int(buffer.frameLength) * MemoryLayout<Float>.size)
        }
        
        return copy
    }
}

// Main CLI interface
func main() {
    print("🎤 Voice Isolation CLI")
    print("Using AUSoundIsolation Audio Unit")
    print(String(repeating: "=", count: 40))
    
    let arguments = CommandLine.arguments
    
    // Check for flags
    var monoOutput = false
    var filteredArgs = [String]()
    
    for arg in arguments {
        if arg == "--mono" {
            monoOutput = true
        } else {
            filteredArgs.append(arg)
        }
    }
    
    guard filteredArgs.count == 3 else {
        print("Usage:")
        print("  \(filteredArgs[0]) <input.wav> <output.wav> [--mono]")
        print("  --mono    Convert output to mono (takes right channel with voice)")
        exit(1)
    }
    
    let inputPath = filteredArgs[1]
    let outputPath = filteredArgs[2]
    
    if monoOutput {
        print("🔀 Mono output mode enabled")
    }
    
    let processor = VoiceIsolationProcessor()
    let success = processor.processAudioFile(inputPath: inputPath, outputPath: outputPath, monoOutput: monoOutput)
    
    exit(success ? 0 : 1)
}


// Run the CLI
main()
