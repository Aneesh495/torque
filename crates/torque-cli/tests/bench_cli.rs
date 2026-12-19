//! Command-line checks for `torque bench`.

use std::io::{Read, Write};
use std::net::TcpListener;
use std::process::Command;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::Duration;

fn torque() -> Command {
    Command::new(env!("CARGO_BIN_EXE_torque"))
}

#[test]
fn bench_rejects_zero_concurrency() {
    let mut child = torque()
        .args(["bench", "--target", "127.0.0.1:9", "-c", "0", "-r", "10"])
        .stdout(std::process::Stdio::piped())
        .stderr(std::process::Stdio::piped())
        .spawn()
        .expect("spawn torque bench");
    let deadline = std::time::Instant::now() + Duration::from_secs(10);
    let status = loop {
        if let Some(status) = child.try_wait().expect("wait") {
            break status;
        }
        if std::time::Instant::now() > deadline {
            let _ = child.kill();
            panic!("torque bench --concurrency 0 did not exit");
        }
        std::thread::sleep(Duration::from_millis(50));
    };
    let mut stderr = String::new();
    child
        .stderr
        .take()
        .unwrap()
        .read_to_string(&mut stderr)
        .unwrap();
    assert!(!status.success(), "zero concurrency should fail");
    assert_eq!(status.code(), Some(1), "stderr: {stderr}");
    assert!(
        stderr.contains("--concurrency must be at least 1"),
        "unexpected stderr: {stderr}"
    );
    assert!(!stderr.contains("panicked"), "stderr: {stderr}");
}

#[test]
fn bench_sends_every_requested_request() {
    let listener = TcpListener::bind("127.0.0.1:0").expect("bind");
    let addr = listener.local_addr().unwrap();
    let accepted = Arc::new(AtomicUsize::new(0));
    let counter = accepted.clone();
    std::thread::spawn(move || {
        for stream in listener.incoming() {
            let Ok(mut stream) = stream else { break };
            counter.fetch_add(1, Ordering::SeqCst);
            std::thread::spawn(move || {
                let mut buf = [0u8; 1024];
                let _ = stream.read(&mut buf);
                let _ = stream.write_all(
                    b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok",
                );
            });
        }
    });

    for (requests, concurrency) in [(3usize, 2usize), (10, 3), (7, 4), (5, 8)] {
        let before = accepted.load(Ordering::SeqCst);
        let out = torque()
            .args([
                "bench",
                "--target",
                &addr.to_string(),
                "-r",
                &requests.to_string(),
                "-c",
                &concurrency.to_string(),
            ])
            .output()
            .expect("run torque bench");
        let stdout = String::from_utf8_lossy(&out.stdout);
        assert!(out.status.success(), "{stdout}");
        let expected = format!("Successful Calls:   {requests}");
        assert!(
            stdout.contains(&expected),
            "requests={requests} concurrency={concurrency}: {stdout}"
        );
        // Give the accept loop a moment to count the last connection.
        std::thread::sleep(Duration::from_millis(100));
        let seen = accepted.load(Ordering::SeqCst) - before;
        assert_eq!(
            seen, requests,
            "server accepted {seen} of {requests} requests"
        );
    }
}
