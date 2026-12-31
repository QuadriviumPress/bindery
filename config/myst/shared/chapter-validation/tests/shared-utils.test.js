const { describe, test } = require('node:test');
const assert = require('node:assert/strict');
/**
 * Tests for shared-utils.js
 *
 * Tests the core utility functions used across all scripts
 */

const fs = require('fs');
const path = require('path');
const {
  getChapters,
  getImageExtensions,
  runMystCommand,
  getAllMarkdownFiles,
  getChapterCodes
} = require('../shared-utils');

describe('shared-utils', () => {
  describe('getChapters', () => {
    test('should return an object with chapter information', () => {
      const chapters = getChapters();
      assert.notEqual(chapters, undefined);
      assert.equal(typeof chapters, 'object');
    });

    test('each chapter should have dir and file properties', () => {
      const chapters = getChapters();
      const chapterKeys = Object.keys(chapters);

      if (chapterKeys.length > 0) {
        const firstChapter = chapters[chapterKeys[0]];
        assert.ok(Object.hasOwn(firstChapter, 'dir'));
        assert.ok(Object.hasOwn(firstChapter, 'file'));
      }
    });
  });

  describe('getImageExtensions', () => {
    test('should return an array of image extensions', () => {
      const extensions = getImageExtensions();
      assert.equal(Array.isArray(extensions), true);
      assert.ok(extensions.length > 0);
    });

    test('should include common image formats', () => {
      const extensions = getImageExtensions();
      const commonFormats = ['png', 'jpg', 'jpeg', 'gif', 'svg'];

      commonFormats.forEach(format => {
        assert.ok(extensions.includes(format));
      });
    });
  });

  describe('getChapterCodes', () => {
    test('should return an object with chapter code mappings', () => {
      const codes = getChapterCodes();
      assert.notEqual(codes, undefined);
      assert.equal(typeof codes, 'object');
    });

    test('should have valid chapter codes', () => {
      const codes = getChapterCodes();
      const codeValues = Object.values(codes);

      codeValues.forEach(code => {
        assert.equal(typeof code, 'string');
        assert.ok(code.length > 0);
        // Chapter codes should be lowercase
        assert.match(code, /^[a-z]+$/);
      });
    });
  });

  describe('runMystCommand', () => {
    test('should be a function', () => {
      assert.equal(typeof runMystCommand, 'function');
    });

    test('should return object with stdout, stderr, and returnCode', () => {
      // Test with --version which should always work
      const result = runMystCommand(['npx', 'myst', '--version']);
      assert.ok(Object.hasOwn(result, 'returnCode'));
      assert.ok(Object.hasOwn(result, 'stdout'));
      assert.ok(Object.hasOwn(result, 'stderr'));
      assert.equal(typeof result.stdout, 'string');
      assert.equal(typeof result.stderr, 'string');
      assert.equal(typeof result.returnCode, 'number');
    });
  });

  describe('getAllMarkdownFiles', () => {
    test('should be a function', () => {
      assert.equal(typeof getAllMarkdownFiles, 'function');
    });

    test('should return an array', () => {
      const contentDir = 'content';
      if (fs.existsSync(contentDir)) {
        const files = getAllMarkdownFiles(contentDir);
        assert.equal(Array.isArray(files), true);
      }
    });

    test('should only return .md files', () => {
      const contentDir = 'content';
      if (fs.existsSync(contentDir)) {
        const files = getAllMarkdownFiles(contentDir);
        files.forEach(file => {
          assert.match(file, /\.md$/);
        });
      }
    });
  });
});
