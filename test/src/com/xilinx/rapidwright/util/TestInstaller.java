/*
 * Copyright (c) 2026, Advanced Micro Devices, Inc.
 * All rights reserved.
 *
 * This file is part of RapidWright.
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 *
 */

package com.xilinx.rapidwright.util;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.io.UncheckedIOException;
import java.net.InetSocketAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.Assertions;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

public class TestInstaller {

    private static byte[] payload() {
        byte[] data = new byte[65536];
        for (int i = 0; i < data.length; i++) {
            data[i] = (byte) (i * 31);
        }
        return data;
    }

    private static String checksum(byte[] data) {
        return Installer.calculateMD5OfStream(new ByteArrayInputStream(data));
    }

    private static String url(HttpServer server) {
        return "http://127.0.0.1:" + server.getAddress().getPort() + "/data";
    }

    private static void assertNoTemporaryDownloads(Path directory) throws IOException {
        try (Stream<Path> paths = Files.list(directory)) {
            Assertions.assertFalse(paths.anyMatch(p -> p.toString().endsWith(".download")));
        }
    }

    @Test
    public void testDownloadChunkedResponse(@TempDir Path directory) throws IOException {
        byte[] data = payload();
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/data", exchange -> {
            exchange.sendResponseHeaders(200, 0);
            try (OutputStream output = exchange.getResponseBody()) {
                for (int offset = 0; offset < data.length; offset += 1024) {
                    output.write(data, offset, 1024);
                    output.flush();
                }
            } finally {
                exchange.close();
            }
        });
        server.start();
        try {
            Path destination = directory.resolve("nested/data.dat");
            Assertions.assertEquals(data.length, Installer.downloadFile(url(server), destination.toString()));
            Assertions.assertArrayEquals(data, Files.readAllBytes(destination));
        } finally {
            server.stop(0);
        }
    }

    @ParameterizedTest
    @ValueSource(strings = {"checksum", "http-error", "truncated"})
    public void testVerifiedDownloadRecovers(String failure, @TempDir Path directory) throws IOException {
        byte[] data = payload();
        byte[] oldData = {1, 2, 3};
        Path destination = directory.resolve("data.dat");
        Files.write(destination, oldData);
        AtomicInteger requests = new AtomicInteger();
        AtomicBoolean originalPreserved = new AtomicBoolean(true);
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/data", exchange -> {
            if (!Arrays.equals(oldData, Files.readAllBytes(destination))) {
                originalPreserved.set(false);
            }
            int attempt = requests.incrementAndGet();
            boolean fail = attempt <= (failure.equals("checksum") ? 2 : 1);
            byte[] response = fail ? oldData : data;
            int status = fail && failure.equals("http-error") ? 503 : 200;
            long length = fail && failure.equals("truncated") ? data.length : response.length;
            exchange.sendResponseHeaders(status, length);
            try (OutputStream output = exchange.getResponseBody()) {
                output.write(response);
            } finally {
                exchange.close();
            }
        });
        server.start();
        try {
            Assertions.assertEquals(data.length,
                    Installer.downloadFile(url(server), destination.toString(), checksum(data)));
            Assertions.assertEquals(failure.equals("checksum") ? 3 : 2, requests.get());
            Assertions.assertTrue(originalPreserved.get());
            Assertions.assertArrayEquals(data, Files.readAllBytes(destination));
            assertNoTemporaryDownloads(directory);
        } finally {
            server.stop(0);
        }
    }

    @ParameterizedTest
    @ValueSource(booleans = {false, true})
    public void testVerifiedDownloadExhausted(boolean existing, @TempDir Path directory) throws IOException {
        byte[] oldData = {1, 2, 3};
        Path destination = directory.resolve("data.dat");
        if (existing) {
            Files.write(destination, oldData);
        }
        AtomicInteger requests = new AtomicInteger();
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/data", exchange -> {
            requests.incrementAndGet();
            exchange.sendResponseHeaders(200, oldData.length);
            try (OutputStream output = exchange.getResponseBody()) {
                output.write(oldData);
            } finally {
                exchange.close();
            }
        });
        server.start();
        try {
            UncheckedIOException failure = Assertions.assertThrows(UncheckedIOException.class,
                    () -> Installer.downloadFile(url(server), destination.toString(), checksum(payload())));
            Assertions.assertTrue(failure.getMessage().contains("after 5 attempts"));
            Assertions.assertTrue(failure.getCause().getMessage().contains("Checksum mismatch"));
            Assertions.assertEquals(5, requests.get());
            if (existing) {
                Assertions.assertArrayEquals(oldData, Files.readAllBytes(destination));
            } else {
                Assertions.assertFalse(Files.exists(destination));
            }
            assertNoTemporaryDownloads(directory);
        } finally {
            server.stop(0);
        }
    }

    @Test
    public void testVerifiedDownloadCreatesDirectories(@TempDir Path directory) throws IOException {
        byte[] data = payload();
        Path source = directory.resolve("source.dat");
        Files.write(source, data);
        Path destination = directory.resolve("nested/data.dat");
        Assertions.assertEquals(data.length,
                Installer.downloadFile(source.toUri().toString(), destination.toString(), checksum(data)));
        Assertions.assertArrayEquals(data, Files.readAllBytes(destination));
        assertNoTemporaryDownloads(destination.getParent());
    }
}
