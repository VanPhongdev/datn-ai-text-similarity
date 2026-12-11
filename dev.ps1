$ErrorActionPreference = 'Stop'

$backendDir = Join-Path $PSScriptRoot 'backend'
$frontendDir = Join-Path $PSScriptRoot 'frontend'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'

$busyPorts = foreach ($port in 8000, 5173) {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $port)
    try {
        $listener.ExclusiveAddressUse = $true
        $listener.Start()
    } catch [System.Net.Sockets.SocketException] {
        $port
    } finally {
        $listener.Stop()
    }
}
if ($busyPorts) {
    throw "Cannot bind to 127.0.0.1 on port(s) $($busyPorts -join ', '). Existing processes were left running."
}

if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Missing .venv\Scripts\python.exe. Set up the backend environment first.'
}
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
    throw 'npm.cmd was not found on PATH. Install Node.js first.'
}
if (-not (Test-Path -LiteralPath (Join-Path $frontendDir 'node_modules\vite\bin\vite.js') -PathType Leaf)) {
    throw 'Frontend dependencies are missing. Run npm ci in frontend first.'
}

# A Windows job owns both process trees, including workers replaced by Uvicorn reload.
# Children start suspended so they cannot create descendants before joining the job.
# Separate console process groups let this script handle Ctrl+C and close the job.
if (-not ('SimilarityDevJob' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;
using Microsoft.Win32.SafeHandles;

public sealed class SimilarityDevJob : IDisposable
{
    private readonly SafeFileHandle job;
    private const uint KillOnJobClose = 0x2000;
    private const uint CreateSuspended = 0x04;
    private const uint CreateNewProcessGroup = 0x0200;
    private const int ExtendedLimitInformation = 9;

    [StructLayout(LayoutKind.Sequential)]
    private struct BasicLimits
    {
        public long ProcessTime, JobTime;
        public uint Flags;
        public UIntPtr MinWorkingSet, MaxWorkingSet;
        public uint ActiveProcesses;
        public UIntPtr Affinity;
        public uint Priority, Scheduling;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct IoCounters
    {
        public ulong ReadOperations, WriteOperations, OtherOperations;
        public ulong ReadBytes, WriteBytes, OtherBytes;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct JobLimits
    {
        public BasicLimits Basic;
        public IoCounters Io;
        public UIntPtr ProcessMemory, JobMemory, PeakProcessMemory, PeakJobMemory;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct StartupInfo
    {
        public int Size;
        public IntPtr Reserved, Desktop, Title;
        public uint X, Y, Width, Height, Columns, Rows, Fill, Flags;
        public ushort ShowWindow, ReservedSize;
        public IntPtr ReservedData, Input, Output, Error;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct ProcessInfo
    {
        public IntPtr Process, Thread;
        public int ProcessId, ThreadId;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern SafeFileHandle CreateJobObject(IntPtr attributes, IntPtr name);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool SetInformationJobObject(SafeFileHandle handle, int kind, ref JobLimits limits, int size);

    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    private static extern bool CreateProcess(string executable, StringBuilder commandLine, IntPtr processAttributes,
        IntPtr threadAttributes, bool inheritHandles, uint flags, IntPtr environment, string directory,
        ref StartupInfo startup, out ProcessInfo info);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool AssignProcessToJobObject(SafeFileHandle handle, IntPtr process);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern uint ResumeThread(IntPtr thread);

    [DllImport("kernel32.dll")]
    private static extern bool TerminateProcess(IntPtr process, uint exitCode);

    [DllImport("kernel32.dll")]
    private static extern bool CloseHandle(IntPtr handle);

    public SimilarityDevJob()
    {
        job = CreateJobObject(IntPtr.Zero, IntPtr.Zero);
        if (job.IsInvalid)
            throw new Win32Exception();

        var limits = new JobLimits();
        limits.Basic.Flags = KillOnJobClose;
        if (!SetInformationJobObject(job, ExtendedLimitInformation, ref limits, Marshal.SizeOf(typeof(JobLimits))))
        {
            var error = new Win32Exception();
            job.Dispose();
            throw error;
        }
    }

    public Process Start(string executable, string arguments, string directory)
    {
        var commandLine = new StringBuilder("\"" + executable + "\" " + arguments);
        var startup = new StartupInfo { Size = Marshal.SizeOf(typeof(StartupInfo)) };
        ProcessInfo info;
        if (!CreateProcess(executable, commandLine, IntPtr.Zero, IntPtr.Zero, true,
            CreateSuspended | CreateNewProcessGroup, IntPtr.Zero, directory, ref startup, out info))
            throw new Win32Exception();

        Process child = null;
        try
        {
            if (!AssignProcessToJobObject(job, info.Process))
                throw new Win32Exception();
            child = Process.GetProcessById(info.ProcessId);
            var handle = child.Handle;
            if (ResumeThread(info.Thread) == uint.MaxValue)
                throw new Win32Exception();
            return child;
        }
        catch
        {
            TerminateProcess(info.Process, 1);
            if (child != null)
                child.Dispose();
            throw;
        }
        finally
        {
            CloseHandle(info.Thread);
            CloseHandle(info.Process);
        }
    }

    public void Dispose()
    {
        job.Dispose();
    }
}
'@
}

$job = [SimilarityDevJob]::new()
try {
    $backend = $job.Start($python, '-m uvicorn main:app --reload --host 127.0.0.1 --port 8000', $backendDir)
    $frontend = $job.Start($env:ComSpec, '/d /c npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort', $frontendDir)
    Write-Host 'Frontend: http://127.0.0.1:5173'
    Write-Host 'Backend:  http://127.0.0.1:8000/docs'
    Write-Host 'Press Ctrl+C to stop both servers.'

    while (-not $backend.HasExited -and -not $frontend.HasExited) {
        Start-Sleep -Milliseconds 250
    }
    if ($backend.HasExited) {
        throw "Backend stopped (exit code $($backend.ExitCode))."
    }
    throw "Frontend stopped (exit code $($frontend.ExitCode))."
} finally {
    $job.Dispose()
}
