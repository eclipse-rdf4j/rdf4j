`redirect-test.p12` contains a public, test-only self-signed localhost certificate and private key.
The alias is `localhost` and both passwords are `changeit`. It is used only by loopback HTTPS tests.
The same fixture is used in the Apache HTTP client module.

Regenerate with:

    keytool -genkeypair -alias localhost -keyalg RSA -keysize 2048 -validity 36500 -dname CN=localhost -ext SAN=dns:localhost,ip:127.0.0.1 -storetype PKCS12 -keystore redirect-test.p12 -storepass changeit -keypass changeit -noprompt
