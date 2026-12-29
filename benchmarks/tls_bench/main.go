// tls_bench measures TLS 1.3 handshake overhead for classical and hybrid PQ groups.
package main

import (
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/json"
	"fmt"
	"io"
	"math/big"
	"net"
	"os"
	"sort"
	"sync"
	"time"
)

const iterations = 5000

type result struct {
	Group         string  `json:"group"`
	MedianUs      float64 `json:"median_us"`
	P99Us         float64 `json:"p99_us"`
	ClientHelloB  int     `json:"client_hello_bytes"`
	ServerHelloB  int     `json:"server_hello_bytes"`
	TotalBytesAvg int     `json:"total_bytes_avg"`
}

// countConn wraps a net.Conn and counts bytes.
type countConn struct {
	net.Conn
	read, written int
}

func (c *countConn) Read(b []byte) (int, error) {
	n, err := c.Conn.Read(b)
	c.read += n
	return n, err
}
func (c *countConn) Write(b []byte) (int, error) {
	n, err := c.Conn.Write(b)
	c.written += n
	return n, err
}

func selfSignedCert() tls.Certificate {
	key, _ := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	tmpl := &x509.Certificate{
		SerialNumber: big.NewInt(1),
		Subject:      pkix.Name{CommonName: "localhost"},
		DNSNames:     []string{"localhost"},
		NotBefore:    time.Now().Add(-time.Hour),
		NotAfter:     time.Now().Add(24 * time.Hour),
		KeyUsage:     x509.KeyUsageDigitalSignature,
		ExtKeyUsage:  []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth},
	}
	certDER, _ := x509.CreateCertificate(rand.Reader, tmpl, tmpl, &key.PublicKey, key)
	return tls.Certificate{Certificate: [][]byte{certDER}, PrivateKey: key}
}

func benchGroup(curveID tls.CurveID, name string, cert tls.Certificate, certPool *x509.CertPool) result {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		panic(err)
	}
	defer ln.Close()

	serverCfg := &tls.Config{
		Certificates:   []tls.Certificate{cert},
		CurvePreferences: []tls.CurveID{curveID},
		MinVersion:     tls.VersionTLS13,
		MaxVersion:     tls.VersionTLS13,
	}
	clientCfg := &tls.Config{
		RootCAs:          certPool,
		CurvePreferences: []tls.CurveID{curveID},
		MinVersion:       tls.VersionTLS13,
		MaxVersion:       tls.VersionTLS13,
		ServerName:       "localhost",
	}

	var durations []float64
	var totalClientBytes, totalServerBytes int

	for i := 0; i < iterations; i++ {
		var wg sync.WaitGroup
		var serverBytes int

		wg.Add(1)
		go func() {
			defer wg.Done()
			rawConn, err := ln.Accept()
			if err != nil {
				return
			}
			sc := &countConn{Conn: rawConn}
			srv := tls.Server(sc, serverCfg)
			srv.Handshake()
			serverBytes = sc.read + sc.written
			srv.Close()
		}()

		rawConn, err := net.Dial("tcp", ln.Addr().String())
		if err != nil {
			panic(err)
		}
		cc := &countConn{Conn: rawConn}
		cli := tls.Client(cc, clientCfg)
		t0 := time.Now()
		err = cli.Handshake()
		d := time.Since(t0)
		if err != nil {
			fmt.Fprintf(os.Stderr, "handshake error for %s: %v\n", name, err)
			cli.Close()
			wg.Wait()
			break
		}
		durations = append(durations, float64(d.Microseconds()))
		totalClientBytes += cc.read + cc.written
		cli.Close()
		wg.Wait()
		totalServerBytes += serverBytes
	}

	sort.Float64s(durations)
	n := len(durations)
	med := durations[n/2]
	p99 := durations[int(float64(n)*0.99)]
	avgBytes := 0
	if n > 0 {
		avgBytes = totalClientBytes / n
	}

	fmt.Printf("  %-25s  median=%7.0f µs  p99=%7.0f µs  bytes=%d\n", name, med, p99, avgBytes)
	return result{
		Group:         name,
		MedianUs:      med,
		P99Us:         p99,
		TotalBytesAvg: avgBytes,
	}
}

func main() {
	fmt.Println("=== TLS 1.3 Handshake Benchmarks ===\n")

	cert := selfSignedCert()
	pool := x509.NewCertPool()
	leaf, _ := x509.ParseCertificate(cert.Certificate[0])
	pool.AddCert(leaf)

	groups := []struct {
		id   tls.CurveID
		name string
	}{
		{tls.X25519, "X25519 (classical)"},
		{tls.X25519MLKEM768, "X25519+ML-KEM-768"},
		{tls.SecP256r1MLKEM768, "P256+ML-KEM-768"},
		{tls.SecP384r1MLKEM1024, "P384+ML-KEM-1024"},
		{tls.MLKEM1024, "ML-KEM-1024 (pure PQ)"},
		{tls.CurveP256, "P-256 (classical)"},
	}

	var results []result
	for _, g := range groups {
		r := benchGroup(g.id, g.name, cert, pool)
		results = append(results, r)
	}

	out := "/tmp/claude-0/s/187865280022/scratchpad/tls_bench_results.json"
	f, _ := os.Create(out)
	enc := json.NewEncoder(f)
	enc.SetIndent("", "  ")
	enc.Encode(results)
	f.Close()
	fmt.Printf("\nResults written to %s\n", out)

	// Also dump a quick summary to stdout
	fmt.Println("\n=== Overhead relative to X25519 baseline ===")
	baseline := results[0].MedianUs
	for _, r := range results {
		overhead := r.MedianUs - baseline
		pct := 0.0
		if baseline > 0 {
			pct = overhead / baseline * 100
		}
		fmt.Printf("  %-25s  +%.0f µs  (+%.1f%%)\n", r.Group, overhead, pct)
	}

	// Shut down
	io.Discard.Write(nil)
}
