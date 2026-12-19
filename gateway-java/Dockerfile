# ============================================================
# Huida（慧答）v2 Java 企业业务治理核心多阶段非 root 生产镜像
# Spring Boot 3.4 WebFlux + HikariCP JDBC + Reactive Redis Lua
# ============================================================
ARG MAVEN_IMAGE=maven:3.9-eclipse-temurin-21-alpine@sha256:308cba8b638ed7e4658cea3f8399066219466211c805f6d5728c3c9c7614661b
ARG JRE_IMAGE=eclipse-temurin:21-jre-alpine@sha256:5d7689f47d670aca766b9503a70bccc2d73b4eb9221ae8f714ae958313c4ce70

FROM ${MAVEN_IMAGE} AS builder
WORKDIR /app
COPY pom.xml .
RUN set -eux; \
    ok=0; \
    for i in 1 2 3 4 5; do \
      if mvn -B -q -Dmaven.wagon.http.retryHandler.count=5 dependency:go-offline; then ok=1; break; fi; \
      echo "Maven dependency resolution failed (attempt $i), retrying"; \
      sleep $((i * 10)); \
    done; \
    [ "$ok" = "1" ]
COPY src ./src
RUN mvn -B -q -Dmaven.wagon.http.retryHandler.count=5 package -DskipTests

FROM ${JRE_IMAGE} AS runtime
WORKDIR /app

RUN apk upgrade --no-cache \
    && apk add --no-cache curl \
    && addgroup -S -g 10001 huida \
    && adduser -S -u 10001 -G huida huida

COPY --from=builder --chown=huida:huida /app/target/*.jar app.jar

USER huida

ENV JAVA_OPTS="-XX:MaxRAMPercentage=75.0 -Djava.security.egd=file:/dev/./urandom"
EXPOSE 8090

HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=5 \
    CMD curl -fsS http://127.0.0.1:8090/api/gateway/health || exit 1

ENTRYPOINT ["sh", "-c", "exec java $JAVA_OPTS -jar /app/app.jar"]
