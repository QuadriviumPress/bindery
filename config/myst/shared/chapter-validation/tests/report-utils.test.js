const { describe, test } = require('node:test');
const assert = require('node:assert/strict');
/**
 * Tests for report-utils.js
 *
 * Tests the report generation utilities
 */

const {
  ReportGenerator,
  MarkdownReportBuilder
} = require('../report-utils');
const fs = require('fs');

describe('report-utils', () => {
  describe('ReportGenerator', () => {
    test('should create a ReportGenerator instance', () => {
      const generator = new ReportGenerator('test-report');
      assert.notEqual(generator, undefined);
      assert.ok(generator instanceof ReportGenerator);
    });

    test('should have required methods', () => {
      const generator = new ReportGenerator('test-report');
      assert.equal(typeof generator.writeMarkdown, 'function');
      assert.equal(typeof generator.writeJson, 'function');
      assert.equal(typeof generator.writeText, 'function');
      assert.equal(typeof generator.writeAll, 'function');
      assert.equal(typeof generator.getPath, 'function');
    });

    test('should generate file paths correctly', () => {
      const generator = new ReportGenerator('test-report');
      const mdPath = generator.getPath('md');
      const jsonPath = generator.getPath('json');

      assert.ok(mdPath.includes('test-report.md'));
      assert.ok(jsonPath.includes('test-report.json'));
    });

    test('should write JSON report', () => {
      const generator = new ReportGenerator('test-report-json');
      const data = { test: 'data', count: 42 };
      const filepath = generator.writeJson(data);

      assert.equal(fs.existsSync(filepath), true);
      const content = JSON.parse(fs.readFileSync(filepath, 'utf8'));
      assert.deepEqual(content, data);

      // Cleanup
      fs.unlinkSync(filepath);
    });

    test('should write markdown report', () => {
      const generator = new ReportGenerator('test-report-md');
      const markdown = '# Test Report\n\nThis is a test.';
      const filepath = generator.writeMarkdown(markdown);

      assert.equal(fs.existsSync(filepath), true);
      const content = fs.readFileSync(filepath, 'utf8');
      assert.equal(content, markdown);

      // Cleanup
      fs.unlinkSync(filepath);
    });
  });

  describe('MarkdownReportBuilder', () => {
    test('should create a MarkdownReportBuilder instance', () => {
      const builder = new MarkdownReportBuilder('Test Report');
      assert.notEqual(builder, undefined);
      assert.ok(builder instanceof MarkdownReportBuilder);
    });

    test('should have formatting methods', () => {
      const builder = new MarkdownReportBuilder('Test');
      assert.equal(typeof builder.addTitle, 'function');
      assert.equal(typeof builder.addSection, 'function');
      assert.equal(typeof builder.addText, 'function');
      assert.equal(typeof builder.addList, 'function');
      assert.equal(typeof builder.addCodeBlock, 'function');
      assert.equal(typeof builder.addTable, 'function');
      assert.equal(typeof builder.addSummary, 'function');
      assert.equal(typeof builder.build, 'function');
    });

    test('should build markdown content', () => {
      const builder = new MarkdownReportBuilder('Test Report');
      builder.addSection('Section 1');
      builder.addText('This is a test report');
      builder.addList(['Item 1', 'Item 2', 'Item 3']);

      const markdown = builder.build();
      assert.equal(typeof markdown, 'string');
      assert.ok(markdown.includes('Test Report'));
      assert.ok(markdown.includes('Section 1'));
      assert.ok(markdown.includes('This is a test report'));
      assert.ok(markdown.includes('- Item 1'));
    });

    test('should format headings correctly', () => {
      const builder = new MarkdownReportBuilder('Main Title');
      builder.addSection('Subsection', 2);
      builder.addSection('Another Section', 3);

      const markdown = builder.build();
      assert.ok(markdown.includes('# Main Title'));
      assert.ok(markdown.includes('## Subsection'));
      assert.ok(markdown.includes('### Another Section'));
    });

    test('should format lists correctly', () => {
      const builder = new MarkdownReportBuilder('Test');
      builder.addList(['First', 'Second', 'Third']);

      const markdown = builder.build();
      assert.ok(markdown.includes('- First'));
      assert.ok(markdown.includes('- Second'));
      assert.ok(markdown.includes('- Third'));
    });

    test('should format code blocks correctly', () => {
      const builder = new MarkdownReportBuilder('Test');
      builder.addCodeBlock('const x = 42;', 'javascript');

      const markdown = builder.build();
      assert.ok(markdown.includes('```javascript'));
      assert.ok(markdown.includes('const x = 42;'));
      assert.ok(markdown.includes('```'));
    });

    test('should chain method calls', () => {
      const builder = new MarkdownReportBuilder('Test');
      const markdown = builder
        .addSection('Section')
        .addText('Content')
        .addList(['Item'])
        .build();

      assert.ok(markdown.includes('Test'));
      assert.ok(markdown.includes('Section'));
      assert.ok(markdown.includes('Content'));
      assert.ok(markdown.includes('- Item'));
    });

    test('should format tables correctly', () => {
      const builder = new MarkdownReportBuilder('Test');
      const headers = ['Name', 'Age', 'City'];
      const rows = [
        ['Alice', '25', 'NYC'],
        ['Bob', '30', 'LA']
      ];
      builder.addTable(headers, rows);

      const markdown = builder.build();
      assert.ok(markdown.includes('Name'));
      assert.ok(markdown.includes('Alice'));
      assert.ok(markdown.includes('Bob'));
    });

    test('should add summary correctly', () => {
      const builder = new MarkdownReportBuilder('Test');
      const summary = {
        'Total': 100,
        'Passed': 95,
        'Failed': 5
      };
      builder.addSummary(summary);

      const markdown = builder.build();
      assert.ok(markdown.includes('Total'));
      assert.ok(markdown.includes('100'));
      assert.ok(markdown.includes('Passed'));
      assert.ok(markdown.includes('95'));
    });
  });
});
